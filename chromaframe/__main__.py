"""Launch the app; Ctrl+C shuts down workers and temporary media."""
import argparse
import webbrowser
from .server import AppServer


def main():
    parser = argparse.ArgumentParser(description="ChromaFrame local video color DNA application")
    parser.add_argument("--port", type=int, default=0, help="Loopback port; zero selects an available port")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with AppServer(args.port) as server:
        url = f"{server.origin}/?launch={server.bootstrap}"
        print(f"ChromaFrame: {url}\nTemporary media: {server.jobs.root}\nPress Ctrl+C to quit.", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever(poll_interval=.25)
        except KeyboardInterrupt:
            print("\nStopping jobs and removing temporary media…", flush=True)


if __name__ == "__main__":
    main()