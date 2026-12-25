from __future__ import annotations
from abc import ABC, abstractmethod

from strict_graph_builder.app.models.documents import RawDocument, CanonicalDocument

class CanonicalAdapter(ABC):
    @abstractmethod
    def can_handle(self, raw_doc: RawDocument) -> bool:
        pass

    @abstractmethod
    def process(self, raw_doc: RawDocument) -> CanonicalDocument:
        pass
