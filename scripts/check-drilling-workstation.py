"""Exercise the running demo in Chromium and save reviewable evidence.

Requires the local API, frontend and seeded BaSyx. Mutates only this simulation
cell, then restores the starting recipe/scenario in a ready cycle, keeping audit
events. --with-agent makes a real call to the configured harness model.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

import httpx
from playwright.sync_api import sync_playwright, expect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend", default="http://localhost:5173")
    parser.add_argument("--backend", default="http://localhost:8000")
    parser.add_argument(
        "--output", type=Path, default=Path("work/records/drilling-workstation-20261103")
    )
    parser.add_argument("--with-agent", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"checks": [], "browser_errors": [], "agent": None}
    api = httpx.Client(base_url=args.backend, timeout=30)

    def snapshot():
        result = api.get("/api/workstation")
        result.raise_for_status()
        return result.json()

    def action(name, **payload):
        state = snapshot()["state"]
        result = api.post(
            "/api/workstation/actions/" + name,
            json={"expected_revision": state["revision"], **payload},
        )
        result.raise_for_status()
        return result.json()["state"]

    original = snapshot()["state"]
    assert original["mode"] == "simulation"
    # Never interrupt somebody's running process to prepare the test.
    if original["phase"] not in ("ready", "completed"):
        raise SystemExit("The simulation is active. Finish or reset it before running this check.")
    if original["phase"] == "completed":
        action("reset")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1600, "height": 1050}, reduced_motion="reduce"
            )
            page = context.new_page()
            page.on("pageerror", lambda error: report["browser_errors"].append(str(error)))
            page.goto(args.frontend + "/#workstation")
            expect(page.locator(".wc-twin-svg")).to_be_visible()
            page.get_by_role("button", name="中文", exact=True).click()
            expect(page.locator("h1")).to_have_text("壁板双机器人协同钻铆")
            # Actual mutable data, not network interception or canned responses.
            changed_speed = 8500 if original["parameters"]["spindle_speed"] != 8500 else 8600
            field = page.locator("#wc-spindle_speed")
            field.fill(str(changed_speed))
            expect(page.get_by_role("button", name="应用工艺参数", exact=True)).to_be_enabled()
            page.get_by_role("button", name="应用工艺参数", exact=True).click()
            expect(page.locator(".wc-notice")).to_contain_text("回读")
            assert snapshot()["state"]["parameters"]["spindle_speed"] == changed_speed
            report["checks"].append("UI recipe write and repository readback")

            page.reload()
            expect(page.locator("#wc-spindle_speed")).to_have_value(str(changed_speed))
            report["checks"].append("Recipe survives a browser reload")
            page.get_by_role("button", name="启动仿真", exact=True).click()
            expect(page.locator(".wc-state-pill")).to_have_text("执行中")
            page.get_by_role("button", name="执行下一步", exact=True).click()
            expect(page.locator(".wc-sequence .current strong")).to_have_text("双侧压紧")
            page.get_by_role("button", name="执行下一步", exact=True).click()
            expect(page.locator(".wc-sequence .current strong")).to_have_text("钻孔")
            assert snapshot()["state"]["telemetry"]["spindle_speed"] == changed_speed
            report["checks"].append("Two-robot process sequencing and spindle telemetry")
            page.screenshot(path=str(args.output / "workstation-zh.png"))

            if args.with_agent:
                expect(page.locator(".wc-compose-status")).to_contain_text(
                    "助手已连接", timeout=30000
                )
                page.get_by_role(
                    "button", name="现在钻孔的设定转速和运行转速是多少？", exact=True
                ).click()
                expect(page.locator(".wc-chat-message.assistant").first).to_be_visible(
                    timeout=180000
                )
                expect(page.locator(".wc-thinking")).to_have_count(0, timeout=180000)
                assert page.locator(".wc-chat-error").count() == 0
                answer = page.locator(".wc-chat-message.assistant").all_text_contents()
                report["agent"] = {
                    "question": "现在钻孔的设定转速和运行转速是多少？",
                    "answer": answer,
                    "actual_speed": changed_speed,
                    "tool_evidence": page.locator(".wc-tool-evidence").text_content(),
                }
                joined = " ".join(answer).replace(",", "")
                assert str(changed_speed) in joined
                page.screenshot(path=str(args.output / "workstation-agent.png"))
                report["checks"].append(
                    "Real harness AgentLoop answer grounded in current AAS speed"
                )

            for fault, label in [
                ("guard_open", "防护门打开"),
                ("low_pressure", "设备气压不足"),
                ("tool_worn", "刀具寿命超限"),
            ]:
                page.get_by_role("button", name=label, exact=True).click()
                expect(page.locator(".wc-fault-banner strong")).to_have_text(label)
                before = snapshot()["state"]
                assert before["phase"] == "fault" and before["telemetry"]["spindle_speed"] == 0
                blocked = api.post(
                    "/api/workstation/actions/advance",
                    json={"expected_revision": before["revision"]},
                )
                assert blocked.status_code == 409
                if fault == "low_pressure":
                    page.screenshot(path=str(args.output / "workstation-fault.png"))
                page.get_by_role("button", name="确认复核并恢复", exact=True).click()
                expect(page.locator(".wc-state-pill")).to_have_text("已暂停")
                page.get_by_role("button", name="继续仿真", exact=True).click()
                expect(page.locator(".wc-state-pill")).to_have_text("执行中")
            report["checks"].append(
                "All three faults block execution and require review plus manual resume"
            )

            page.get_by_role("button", name="暂停", exact=True).click()
            expect(page.locator(".wc-state-pill")).to_have_text("已暂停")
            page.get_by_role("button", name="新一轮演示", exact=True).click()
            expect(page.locator(".wc-state-pill")).to_have_text("就绪")
            page.get_by_role("button", name="EN", exact=True).click()
            expect(page.locator("h1")).to_have_text("Dual-robot panel drilling & riveting")
            expect(page.locator(".wc-chat-header h2")).to_have_text("Workstation assistant")
            if args.with_agent:
                previous_answers = page.locator(".wc-chat-message.assistant").count()
                page.get_by_role(
                    "button",
                    name="What are the drilling setpoint and current spindle speed?",
                    exact=True,
                ).click()
                expect(page.locator(".wc-chat-message.assistant")).to_have_count(
                    previous_answers + 1, timeout=180000
                )
                expect(page.locator(".wc-thinking")).to_have_count(0, timeout=180000)
                answer = page.locator(".wc-chat-message.assistant").last.inner_text()
                assert str(changed_speed) in answer.replace(",", "")
                assert re.search(r"\b0\s*r/min\b", answer)
                report["agent"]["english_idle_answer"] = answer
                report["checks"].append(
                    "English Agent answer separates idle zero speed from recipe setpoint"
                )
            page.screenshot(path=str(args.output / "workstation-en.png"))
            page.get_by_role("button", name="Scenarios & skills", exact=True).click()
            expect(page.locator(".wc-skill-grid article")).to_have_count(14)
            page.locator(".wc-binding-form>label select").select_option("panel_inspection")
            page.get_by_role("button", name="Validate capabilities & apply", exact=True).click()
            expect(page.locator(".wc-notice")).to_contain_text("capability checks passed")
            assert snapshot()["state"]["scenario"] == "panel_inspection"
            page.screenshot(path=str(args.output / "workstation-skills.png"))
            report["checks"].append(
                "English interface and inspection scenario reuse with capability checks"
            )

            page.get_by_role("button", name="Execution records", exact=False).click()
            assert page.locator(".wc-event-list article").count() > 10
            with page.expect_download() as download:
                page.get_by_role("button", name="Export execution records", exact=True).click()
            download.value.save_as(args.output / "exported-events.json")
            assert (
                len(json.loads((args.output / "exported-events.json").read_text())["events"]) > 10
            )
            page.get_by_role("button", name="Asset models", exact=True).click()
            expect(page.locator(".wc-model-resources article")).to_have_count(4)
            expect(page.locator(".wc-model-table>div")).to_have_count(6)
            report["checks"].append(
                "Persistent execution evidence export and four AAS instance models"
            )

            page.get_by_role("button", name="Process workspace", exact=True).click()
            for width in (375, 768, 1024, 1440):
                page.set_viewport_size({"width": width, "height": 1000})
                page.wait_for_timeout(200)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                assert page.locator(".wc").evaluate("e=>e.scrollWidth<=e.clientWidth"), width
                # All primary controls must remain reachable by scrolling.
                page.locator("#workstation-question").scroll_into_view_if_needed()
                expect(page.locator("#workstation-question")).to_be_in_viewport()
                page.locator(".wc-workspace").evaluate("e=>e.scrollTop=0")
                page.locator(".wc").evaluate("e=>e.scrollTop=0")
                page.screenshot(path=str(args.output / f"workstation-{width}.png"))
            report["checks"].append(
                "375/768/1024/1440 layouts, no horizontal overflow, reachable chat"
            )
            assert not report["browser_errors"]
            browser.close()
    finally:
        state = snapshot()["state"]
        if state["phase"] == "fault":
            action("recover")
            state = snapshot()["state"]
        if state["phase"] == "running":
            action("pause")
        action("reset")
        action("recipe", parameters=original["parameters"])
        action("scenario", scenario=original["scenario"], roles=original["roles"])
        report["final_state"] = snapshot()["state"]
        (args.output / "browser-verification.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        api.close()
    print(
        json.dumps(
            {
                "passed": report["checks"],
                "browser_errors": report["browser_errors"],
                "agent_verified": bool(report["agent"]),
                "output": str(args.output),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
