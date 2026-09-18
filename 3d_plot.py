"""Compatibility entry point. Prefer `python -m chromaframe` for the full app."""
import argparse
from pathlib import Path
import threading
import numpy as np
from matplotlib.colors import hsv_to_rgb
import plotly.graph_objects as go
from chromaframe.analysis import analyze
from chromaframe.probe import probe
from chromaframe.storage import load_legacy


def plotData(data, filename):
    colors = [f"rgb({r},{g},{b})" for r, g, b in np.rint(hsv_to_rgb(data) * 255).astype(int)]
    figure = go.Figure(go.Scatter3d(x=data[:, 0], y=data[:, 1], z=data[:, 2], mode="markers",
                                  marker={"size": 4, "color": colors}))
    figure.update_layout(title=f"{filename} — legacy HSV plot (no timestamps)",
                         scene={"xaxis": {"title": "Hue", "range": [0, 1]},
                                "yaxis": {"title": "Saturation", "range": [0, 1]},
                                "zaxis": {"title": "Value", "range": [0, 1]}, "aspectmode": "cube"})
    figure.show()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?")
    parser.add_argument("data_path", nargs="?")
    parser.add_argument("--max-samples", type=int, default=10000)
    args = parser.parse_args()
    if not args.source:
        from chromaframe.server import AppServer
        import webbrowser
        with AppServer() as server:
            webbrowser.open(f"{server.origin}/?launch={server.bootstrap}")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    elif args.source == "load":
        if not args.data_path:
            parser.error("load requires a .npy path")
        plotData(load_legacy(args.data_path), Path(args.data_path).name)
    else:
        cancel = threading.Event()
        media = probe(args.source, cancel)
        samples = []
        try:
            analyze(media, args.max_samples, cancel, samples.append,
                    lambda phase, done, total: print(f"{phase}: {done}/{total}", flush=True))
        except KeyboardInterrupt:
            cancel.set()
            raise
        data = np.array([sample["hsv"] for sample in samples])
        directory = Path("data")
        directory.mkdir(exist_ok=True)
        destination = directory / f"{Path(args.source).stem}.npy"
        np.save(destination, data)
        print(f"Saved {destination.resolve()}")
        plotData(data, Path(args.source).name)


if __name__ == "__main__":
    main()