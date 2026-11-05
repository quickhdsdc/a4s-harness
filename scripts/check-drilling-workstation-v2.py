"""Browser acceptance against an isolated BaSyx/API, preserving the user's cycle.

Seed a disposable BaSyx on 8091 and serve the upgraded API on 8001 with a separate
A4S_HOME/data directory. The browser proxies API HTTP requests to that service.
It never resets or modifies the user's primary workstation on 8081/8000.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import re

import httpx
from playwright.sync_api import sync_playwright, expect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", default="http://localhost:8001")
    parser.add_argument("--frontend", default="http://localhost:5173")
    parser.add_argument(
        "--output", type=Path, default=Path("work/records/drilling-upgrade-20261103")
    )
    parser.add_argument("--with-agent", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    api = httpx.Client(base_url=args.backend, timeout=30)
    assert api.get("/health").json()["repository"] == "http://localhost:8091", (
        "Use an isolated repository"
    )
    primary_before = httpx.get("http://localhost:8000/api/workstation", timeout=30).json()["state"]
    report = {"checks": [], "browser_errors": [], "agent": None}
    fixture = args.output / "process-sample.json"
    fixture.write_text(
        json.dumps({"spindle_speed": 9000, "unit": "r/min", "origin": "acceptance_fixture"}),
        encoding="utf-8",
    )
    try:
        with sync_playwright() as p:
            expect.set_options(timeout=30000)
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1680, "height": 1080}, reduced_motion="reduce"
            )
            context.route(
                "http://localhost:8000/**",
                lambda route: route.continue_(
                    url=route.request.url.replace("http://localhost:8000", args.backend)
                ),
            )
            page = context.new_page()
            page.on("pageerror", lambda error: report["browser_errors"].append(str(error)))
            page.goto(args.frontend + "/#workstation")
            expect(page.locator(".wc-profile-form")).to_be_visible()
            page.get_by_role("button", name="中文", exact=True).click()
            assert (
                float(
                    page.locator(".wc-field label").first.evaluate(
                        "e=>parseFloat(getComputedStyle(e).fontSize)"
                    )
                )
                >= 15
            )
            assert (
                float(
                    page.locator(".wc-welcome p").evaluate(
                        "e=>parseFloat(getComputedStyle(e).fontSize)"
                    )
                )
                >= 16
            )
            separator = page.get_by_role("separator")
            initial = page.locator(".wc-chat").bounding_box()["width"]
            box = separator.bounding_box()
            page.mouse.move(box["x"] + box["width"] / 2, box["y"] + 180)
            page.mouse.down()
            page.mouse.move(box["x"] - 190, box["y"] + 180, steps=10)
            page.mouse.up()
            changed = page.locator(".wc-chat").bounding_box()["width"]
            assert changed > initial + 140
            separator.focus()
            page.keyboard.press("ArrowRight")
            assert page.locator(".wc-chat").bounding_box()["width"] < changed - 15
            width = page.locator(".wc-chat").bounding_box()["width"]
            page.reload()
            expect(page.locator(".wc-profile-form")).to_be_visible()
            assert abs(page.locator(".wc-chat").bounding_box()["width"] - width) < 5
            page.get_by_role("separator").focus()
            page.keyboard.press("Home")
            report["checks"].append(
                "Larger typography, pointer/keyboard resize and persisted pane width"
            )

            profile_select = page.locator(".wc-profile-form select").nth(0)
            assert profile_select.locator("option").count() == 9
            profile_select.select_option("pcd_07_c")
            page.locator(".wc-profile-form select").nth(1).select_option("case_3")
            page.get_by_role("button", name="应用配置并载入配方", exact=True).click()
            expect(page.locator(".wc-notice")).to_contain_text("PCD")
            assert api.get("/api/workstation").json()["state"]["profile_key"] == "pcd_07_c"
            page.get_by_role("button", name="锪窝", exact=True).click()
            expect(page.locator("#wc-countersink_offset")).to_have_value("-0.38")
            page.get_by_role("button", name="铆接", exact=True).click()
            expect(page.locator(".wc-program tbody tr")).to_have_count(13)
            page.get_by_role("spinbutton", name="第3段时间", exact=True).fill("175")
            page.get_by_role("button", name="应用工艺参数", exact=True).click()
            expect(page.locator(".wc-notice")).to_contain_text("回读")
            state = api.get("/api/workstation").json()["state"]
            assert state["rivet_segments"]["segment_03"]["duration_ms"] == 175
            page.screenshot(path=str(args.output / "profile-segments-zh.png"))
            page.reload()
            expect(page.locator(".wc-profile-form")).to_be_visible()
            expect(page.locator(".wc-profile-form select").nth(1)).to_have_value("case_3")
            page.get_by_role("button", name="铆接", exact=True).click()
            expect(page.get_by_role("spinbutton", name="第3段时间", exact=True)).to_have_value(
                "175"
            )
            report["checks"].append(
                "Nine PCD choices, condition binding and complete 13-segment program persist in AAS"
            )

            # Complete stages through the real isolated API and inspect the contract's effect.
            def action(name):
                s = api.get("/api/workstation").json()["state"]
                result = api.post(
                    "/api/workstation/actions/" + name, json={"expected_revision": s["revision"]}
                )
                result.raise_for_status()
                return result.json()["state"]

            action("start")
            for _ in range(5):
                state = action("advance")
            assert state["step"] == 5 and state["telemetry"]["clamp_force"] == 0
            state = action("advance")
            assert len(state["events"][-1]["details"]["rivet_segments"]) == 13
            action("pause")
            action("reset")
            report["checks"].append(
                "Riveting uses the bound program and removes gun-side clamping as the PCD requires"
            )

            page.get_by_role("button", name="数据接入", exact=True).click()
            expect(page.locator(".wc-modality-list button")).to_have_count(7)
            page.get_by_role("button", name=re.compile("钻铆设备过程数据")).click()
            page.get_by_role("combobox", name="接入方式", exact=True).select_option("http_push")
            page.get_by_role("combobox", name="关联设备 / AAS 资源", exact=True).select_option("r1")
            page.get_by_role("button", name="保存数据源配置", exact=True).click()
            expect(page.locator(".wc-notice")).to_contain_text("配置已保存")
            page.get_by_label("选择样本文件", exact=True).set_input_files(fixture)
            page.get_by_label("信号单位（可选）", exact=True).fill("r/min")
            page.get_by_role("combobox", name="数据性质", exact=True).select_option("simulation")
            page.get_by_role("button", name="校验并入库", exact=True).click()
            expect(page.locator(".wc-notice")).to_contain_text("已入库")
            expect(page.locator(".wc-data-table tbody tr")).to_have_count(1)
            assert api.get("/api/workstation/data").json()["storage"]["sample_count"] == 1
            assert (
                "missing_capture_time"
                in api.get("/api/workstation/data/samples").json()[0]["metadata"]["quality_flags"]
            )
            page.screenshot(path=str(args.output / "data-intake-zh.png"))
            page.reload()
            expect(page.locator(".wc-profile-form")).to_be_visible()
            page.get_by_role("button", name="数据接入", exact=True).click()
            page.get_by_role("button", name=re.compile("钻铆设备过程数据")).click()
            expect(page.locator(".wc-data-table tbody tr")).to_have_count(1)
            report["checks"].append(
                "Seven AAS data contracts, persisted source config and real JSON payload/metadata ingestion"
            )

            page.get_by_role("button", name=re.compile("振动传感数据")).click()
            page.get_by_role("combobox", name="接入方式", exact=True).select_option("database")
            page.get_by_role("textbox", name=re.compile("^数据库连接配置引用")).fill(
                "A4S_DATA_ACCEPTANCE_DB"
            )
            page.get_by_role("button", name="保存数据源配置", exact=True).click()
            expect(page.locator(".wc-notice")).to_contain_text("配置已保存")
            expect(page.locator(".wc-data-section").first.locator(".wc-chip")).to_have_text(
                "适配器待接入"
            )
            page.get_by_role("button", name="EN", exact=True).click()
            expect(page.locator(".wc-data-intro h2")).to_have_text("Multimodal data intake")
            expect(page.locator(".wc-data-section").first.locator(".wc-chip")).to_have_text(
                "Adapter reserved"
            )
            page.screenshot(path=str(args.output / "data-intake-en.png"))
            report["checks"].append(
                "External database configuration persists without claiming a live connection; bilingual data UI"
            )

            for width in (375, 768, 1024, 1440):
                page.set_viewport_size({"width": width, "height": 1000})
                page.wait_for_timeout(200)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                assert page.locator(".wc").evaluate("e=>e.scrollWidth<=e.clientWidth"), width
                page.locator("#workstation-question").scroll_into_view_if_needed()
                expect(page.locator("#workstation-question")).to_be_in_viewport()
                page.locator(".wc").evaluate("e=>e.scrollTop=0")
                page.locator(".wc-workspace").evaluate("e=>e.scrollTop=0")
                page.screenshot(path=str(args.output / f"data-responsive-{width}.png"))
            assert not report["browser_errors"]
            report["checks"].append(
                "Responsive 375/768/1024/1440 layouts, reachable controls and no horizontal page overflow"
            )
            browser.close()
        if args.with_agent:
            report["agent"] = asyncio.run(check_agent(args.backend))
            joined = " ".join(report["agent"]["answers"])
            assert "07-C" in joined and "0.38" in joined and "13" in joined
            report["checks"].append(
                "Real Agent reads selected RI-07-C instead of hardcoded RI-04-B"
            )
        primary_after = httpx.get("http://localhost:8000/api/workstation", timeout=30).json()[
            "state"
        ]
        assert primary_before == primary_after, (
            "Primary execution changed during the isolated check"
        )
        report["primary_execution_unchanged"] = True
    finally:
        (args.output / "v2-browser-verification.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        api.close()
    print(
        json.dumps(
            {
                "checks": report["checks"],
                "browser_errors": report["browser_errors"],
                "primary_unchanged": report.get("primary_execution_unchanged"),
                "agent_verified": bool(report["agent"]),
            },
            indent=2,
        )
    )


async def check_agent(backend):
    import websockets

    answers, tools = [], []
    async with websockets.connect(
        backend.replace("http:", "ws:") + "/ws/chat", max_size=10 * 1024 * 1024
    ) as socket:
        await socket.send(
            json.dumps(
                {
                    "message": "请读取当前所选PCD工艺配置：给出文件名、锪窝参考值、铆接分段数量，并指出资料中是否有厚度范围疑点。",
                    "workstation_context": {
                        "aas_id": "urn:a4s:drilling-riveting:cell:01",
                        "language": "zh",
                    },
                },
                ensure_ascii=False,
            )
        )
        async with asyncio.timeout(180):
            async for raw in socket:
                frame = json.loads(raw)
                if frame.get("type") == "error":
                    raise RuntimeError(frame.get("content"))
                if frame.get("type") == "assistant_message":
                    answers.append(frame["content"])
                if frame.get("type") == "tool_call":
                    tools.append(frame)
                if frame.get("type") == "complete":
                    if not answers and (frame.get("result") or frame.get("content")):
                        answers.append(frame.get("result") or frame["content"])
                    break
    return {"answers": answers, "tools": tools}


if __name__ == "__main__":
    main()
