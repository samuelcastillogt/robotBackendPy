from datetime import datetime
import base64

from playwright.async_api import async_playwright

from .service import FlowService
from .schemas import ExecutionResult


class FlowRunner:
    def __init__(self, service: FlowService):
        self.service = service

    async def execute(self, flow_id: str) -> ExecutionResult:
        flow = await self.service.get_flow(flow_id)
        started = datetime.utcnow()

        try:
            target_url = flow.targetUrl or _find_initial_url(flow)
            if not target_url:
                raise ValueError("No se encontró URL para ejecutar el flujo")

            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=True)
                page = await browser.new_page()
                await page.goto(target_url, wait_until="networkidle")
                screenshot = await page.screenshot(full_page=True)
                await browser.close()

            encoded = base64.b64encode(screenshot).decode("ascii")
            return ExecutionResult(
                flowId=flow_id,
                startedAt=started,
                completedAt=datetime.utcnow(),
                status="success",
                screenshotBase64=encoded,
            )
        except Exception as exc:  # pylint: disable=broad-except
            return ExecutionResult(
                flowId=flow_id,
                startedAt=started,
                completedAt=datetime.utcnow(),
                status="error",
                message=str(exc),
            )


def _find_initial_url(flow):
    for block in sorted(flow.blocks, key=lambda b: b.displayOrder):
        if block.actionType == "web.navigate":
            value = block.parameters.get("url")
            if isinstance(value, str) and value:
                return value
    return None
