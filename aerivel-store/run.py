"""Start the local-only fictional storefront."""
import argparse
import uvicorn
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--port",type=int,default=8770)
    args=parser.parse_args()
    if not 1024<=args.port<=65535:parser.error("Port must be 1024–65535.")
    print(f"Open http://127.0.0.1:{args.port} — fictional checkout only.")
    uvicorn.run("app:app",host="127.0.0.1",port=args.port,log_level="warning")
