"""Private HTTP API. The web server sends bytes, never host paths."""
import asyncio
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import tornado.web
from main import analyze_image
from filters.score_calculator import calculate_quality_score
from ollama.ollama_access import stream_recommendations, warmup

cv_pool = ThreadPoolExecutor(max_workers=1)
llm_pool = ThreadPoolExecutor(max_workers=2)


def evaluate(body):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "photo"
        path.write_bytes(body)
        result = analyze_image(str(path))
    if "error" not in result:
        result["quality_score"] = calculate_quality_score(result)
    return result


class Health(tornado.web.RequestHandler):
    def get(self):
        self.write({"ok": True})


class Analyze(tornado.web.RequestHandler):
    async def post(self):
        loop = asyncio.get_running_loop()
        try:
            result = await asyncio.wait_for(loop.run_in_executor(cv_pool, evaluate, self.request.body), 26)
        except asyncio.TimeoutError:
            raise tornado.web.HTTPError(504)
        self.set_header("Content-Type", "application/json")
        self.finish(json.dumps(result, default=lambda x: x.item(), allow_nan=False))


class Advice(tornado.web.RequestHandler):
    async def post(self):
        data = json.loads(self.request.body)
        chunks = stream_recommendations(data)
        self.set_header("Content-Type", "text/plain; charset=utf-8")
        loop = asyncio.get_running_loop()
        while True:
            part = await loop.run_in_executor(llm_pool, next, chunks, None)
            if part is None:
                break
            self.write(part)
            await self.flush()


async def serve():
    app = tornado.web.Application([(r"/health", Health), (r"/analysis", Analyze), (r"/advice", Advice)])
    app.listen(8080, max_body_size=10 * 1024 * 1024)
    llm_pool.submit(warmup)
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(serve())
