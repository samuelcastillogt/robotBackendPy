from __future__ import annotations

import base64
from datetime import datetime
from typing import Dict

from playwright.async_api import Locator, TimeoutError as PlaywrightTimeoutError, async_playwright

from .service import FlowService
from .schemas import ExecutionResult, ExecutionStep, FlowBlock


class FlowRunner:
    def __init__(self, service: FlowService):
        self.service = service

    async def execute(self, flow_id: str) -> ExecutionResult:
        flow = await self.service.get_flow(flow_id)
        started = datetime.utcnow()
        steps: list[ExecutionStep] = []
        status = "success"
        message = None

        try:
            target_url = flow.targetUrl or _find_initial_url(flow)
            if not target_url:
                raise ValueError("No se encontró URL para ejecutar el flujo")

            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=True)
                page = await browser.new_page()
                alias_locators: Dict[str, Locator] = {}

                for block in sorted(flow.blocks, key=lambda b: b.displayOrder):
                    try:
                        await self._execute_block(page, block, alias_locators)
                        steps.append(ExecutionStep(blockId=block.blockId, actionType=block.actionType, status="success"))
                    except Exception as exc:  # pylint: disable=broad-except
                        steps.append(
                            ExecutionStep(
                                blockId=block.blockId,
                                actionType=block.actionType,
                                status="error",
                                message=str(exc),
                            )
                        )
                        status = "error"
                        message = str(exc)
                        break

                screenshot = await page.screenshot(full_page=True)
                await browser.close()

            encoded = base64.b64encode(screenshot).decode("ascii")
            return ExecutionResult(
                flowId=flow_id,
                startedAt=started,
                completedAt=datetime.utcnow(),
                status=status,
                screenshotBase64=encoded,
                message=message,
                steps=steps,
            )
        except Exception as exc:  # pylint: disable=broad-except
            if not message:
                message = str(exc)
            return ExecutionResult(
                flowId=flow_id,
                startedAt=started,
                completedAt=datetime.utcnow(),
                status="error",
                message=message,
                steps=steps,
            )

    async def _execute_block(self, page, block: FlowBlock, aliases: Dict[str, Locator]) -> None:  # type: ignore[override]
        params = block.parameters or {}
        action = block.actionType
        if action == "web.navigate":
            await self._handle_navigate(page, params)
            return
        if action == "web.findInput":
            await self._handle_find_input(page, block, params, aliases)
            return
        if action == "web.typeText":
            await self._handle_type_text(page, params, aliases)
            return
        if action == "web.click":
            await self._handle_click(page, params, aliases)
            return
        if action == "web.pressEnter":
            await self._handle_press_enter(page, params, aliases)
            return
        if action == "web.assertVisible":
            await self._handle_assert_visible(page, params, aliases)
            return

        raise ValueError(f"Acción {action} no soportada en ejecución")

    async def _handle_navigate(self, page, params):
        url = params.get("url")
        if not isinstance(url, str) or not url:
            raise ValueError("URL requerida en web.navigate")
        wait_for = params.get("waitFor") or "load"
        wait_until = "networkidle" if wait_for == "networkidle" else "load"
        await page.goto(url, wait_until=wait_until)

    async def _handle_find_input(self, page, block: FlowBlock, params, aliases: Dict[str, Locator]):
        selector_obj = params.get("selector") or {}
        strategy = selector_obj.get("strategy") or params.get("selector.strategy") or "css"
        value = selector_obj.get("value") or params.get("selector.value")
        if not isinstance(value, str) or not value:
            raise ValueError("Selector requerido en web.findInput")
        locator = self._locator_from_strategy(page, strategy, value).first
        try:
            await locator.wait_for(state="visible", timeout=5000)
        except PlaywrightTimeoutError as exc:  # pylint: disable=broad-except
            raise ValueError(f"No se encontró el selector {value}") from exc

        alias_name = params.get("alias") or (block.outputs or {}).get("elementRef")
        if isinstance(alias_name, str) and alias_name:
            aliases[alias_name] = locator
            aliases[f"ref-{alias_name}"] = locator

    async def _handle_type_text(self, page, params, aliases):
        target_ref = params.get("targetRef")
        if not isinstance(target_ref, str) or not target_ref:
            raise ValueError("targetRef requerido en web.typeText")
        locator = self._resolve_locator(page, target_ref, aliases)
        text = params.get("text")
        if not isinstance(text, str):
            raise ValueError("Texto requerido en web.typeText")
        delay = int(params.get("delayBetweenChars") or 0)
        await locator.click()
        await locator.fill("")
        await locator.type(text, delay=delay)

    async def _handle_click(self, page, params, aliases):
        target_ref = params.get("targetRef")
        if not isinstance(target_ref, str) or not target_ref:
            raise ValueError("targetRef requerido en web.click")
        locator = self._resolve_locator(page, target_ref, aliases)
        await locator.click()
        wait_after = int(params.get("waitAfter") or 0)
        if wait_after > 0:
            await page.wait_for_timeout(wait_after)

    async def _handle_press_enter(self, page, params, aliases):
        target_ref = params.get("targetRef")
        if not isinstance(target_ref, str) or not target_ref:
            raise ValueError("targetRef requerido en web.pressEnter")
        locator = self._resolve_locator(page, target_ref, aliases)
        await locator.press("Enter")
        wait_after = int(params.get("waitAfter") or 0)
        if wait_after > 0:
            await page.wait_for_timeout(wait_after)

    async def _handle_assert_visible(self, page, params, aliases):
        selector_obj = params.get("selector") or {}
        strategy = selector_obj.get("strategy") or params.get("selector.strategy") or "css"
        value = selector_obj.get("value") or params.get("selector.value")
        if isinstance(value, str) and value:
            locator = self._locator_from_strategy(page, strategy, value).first
        else:
            target_ref = params.get("targetRef")
            if not target_ref:
                raise ValueError("Debe proporcionar selector o referencia en web.assertVisible")
            locator = self._resolve_locator(page, target_ref, aliases)
        timeout = int(params.get("timeoutMs") or 5000)
        await locator.wait_for(state="visible", timeout=timeout)

    def _locator_from_strategy(self, page, strategy: str, value: str) -> Locator:
        if strategy == "xpath":
            return page.locator(f"xpath={value}")
        if strategy == "testId":
            return page.get_by_test_id(value)
        return page.locator(value)

    def _resolve_locator(self, page, target_ref: str, aliases: Dict[str, Locator]) -> Locator:
        if target_ref in aliases:
            return aliases[target_ref]
        if target_ref.startswith("css="):
            return page.locator(target_ref.removeprefix("css="))
        if target_ref.startswith("xpath="):
            return page.locator(f"xpath={target_ref.removeprefix('xpath=')}")
        if target_ref.startswith("testId="):
            return page.get_by_test_id(target_ref.removeprefix("testId="))
        return page.locator(target_ref)


def _find_initial_url(flow):
    for block in sorted(flow.blocks, key=lambda b: b.displayOrder):
        if block.actionType == "web.navigate":
            value = block.parameters.get("url")
            if isinstance(value, str) and value:
                return value
    return None
