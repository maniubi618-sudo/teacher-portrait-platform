import os
from waitress import serve
from backend.app import create_app

app = create_app()
if __name__ == "__main__":
    host, port = os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", "5000"))
    print(f"教师画像平台 API: http://{host}:{port}", flush=True)
    serve(app, host=host, port=port, threads=4)
