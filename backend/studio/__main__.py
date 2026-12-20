"""Start the Model Studio. Run from the project folder: python backend/studio"""

import sys
from pathlib import Path

import uvicorn

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    uvicorn.run("studio.app:app", host="127.0.0.1", port=8001)
