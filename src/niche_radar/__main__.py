"""Enable ``python -m niche_radar`` (works without an installed console script)."""
from .cli.app import app

if __name__ == "__main__":
    app()
