"""Programmatic LM Studio model (un)loading via the ``lms`` CLI.

The context length (``n_ctx``) is a *load-time* parameter in LM Studio: it
sizes the KV cache when the model is loaded and **cannot** be overridden per
request through the OpenAI/Anthropic-compatible endpoint the agents talk to
(LM Studio ignores load config for an already-loaded model). So to run the
benchmark with a chosen n_ctx we must (re)load each model with that context
length before its cases run — this loader does it via the ``lms`` CLI so no
manual UI intervention is needed.
"""

import logging
import shutil
import subprocess
from pathlib import Path

from text_to_sql_benchmark.config import LMStudioConfig

logger = logging.getLogger(__name__)

_DEFAULT_LMS = Path.home() / ".lmstudio" / "bin" / "lms"


class LMStudioLoader:
    """Loads/unloads LM Studio models with a configured n_ctx."""

    def __init__(self, cfg: LMStudioConfig):
        self.cfg = cfg
        self.lms = self._resolve_binary(cfg.lms_path)

    @staticmethod
    def _resolve_binary(configured: str | None) -> str:
        """Find the ``lms`` binary: config > PATH > default install path."""
        if configured:
            return configured
        found = shutil.which("lms")
        if found:
            return found
        if _DEFAULT_LMS.exists():
            return str(_DEFAULT_LMS)
        raise FileNotFoundError(
            "lms CLI not found. Install LM Studio's CLI or set "
            "[lmstudio].lms_path in config.toml."
        )

    def ensure_loaded(self, model: str) -> None:
        """(Re)load *model* with its resolved n_ctx.

        Unloads currently loaded models first when ``unload_before_load`` is
        set, so the model runs alone with the requested context length.
        """
        if not self.cfg.enabled:
            return

        ctx = self.cfg.ctx_for(model)
        if self.cfg.unload_before_load:
            self._run([self.lms, "unload", "--all"], check=False)

        cmd = [self.lms, "load", model, "-c", str(ctx), "-y"]
        if self.cfg.gpu:
            cmd += ["--gpu", self.cfg.gpu]

        logger.info("LM Studio: loading %s with n_ctx=%d", model, ctx)
        self._run(cmd, check=True)

    def unload_all(self) -> None:
        """Unload every loaded model (best-effort, leaves a clean state)."""
        if not self.cfg.enabled:
            return
        self._run([self.lms, "unload", "--all"], check=False)

    def _run(self, cmd: list[str], check: bool) -> subprocess.CompletedProcess:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            msg = result.stderr.strip() or result.stdout.strip()
            if check:
                raise RuntimeError(f"`{' '.join(cmd)}` failed: {msg}")
            logger.debug("non-fatal `%s` failure: %s", " ".join(cmd), msg)
        return result
