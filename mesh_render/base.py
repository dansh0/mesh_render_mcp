from abc import ABC, abstractmethod
import numpy as np
from .views import CameraView


class Overlay(ABC):
    pass


class MeshRenderer(ABC):
    @abstractmethod
    def load(self, path: str) -> None: ...

    @abstractmethod
    def render_view(self, view: CameraView, width: int = 400, height: int = 300, **kwargs) -> np.ndarray:
        """Return HxWx3 uint8 RGB array."""
        ...

    @abstractmethod
    def render_views(
        self,
        views: list[CameraView],
        width: int = 400,
        height: int = 300,
        **kwargs,
    ) -> dict[str, np.ndarray]:
        """Return dict of view name → HxWx3 uint8 RGB array."""
        ...

    @abstractmethod
    def set_overlay(self, overlay: Overlay) -> None: ...

    @abstractmethod
    def clear_overlays(self) -> None: ...

    @abstractmethod
    def close(self) -> None:
        """Release GPU/renderer resources."""
        ...
