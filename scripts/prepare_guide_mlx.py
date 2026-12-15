"""Download and verify the pinned stock MLX checkpoint for the guide."""
from pathlib import Path
import sys

from local_ai_qlora import MINISTRAL_RUN, prepare_ministral, verify_ministral_weights

if __name__ == '__main__':
    python = Path(sys.executable)
    MINISTRAL_RUN.mkdir(parents=True, exist_ok=True)
    prepare_ministral(MINISTRAL_RUN, python, allow_download=True)
    verify_ministral_weights(MINISTRAL_RUN, python, allow_download=True)
    print('Verified stock Ministral:', MINISTRAL_RUN / 'model')
