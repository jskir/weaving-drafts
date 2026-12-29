import argparse

import uvicorn

from weaving.web import create_app

parser = argparse.ArgumentParser(description="Run the weaving draft editor.")
parser.add_argument("--port", type=int, default=8100)
args = parser.parse_args()

uvicorn.run(create_app(), host="127.0.0.1", port=args.port)
