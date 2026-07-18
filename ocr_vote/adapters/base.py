"""Interface adapter: mỗi engine đọc output thô -> Block chuẩn hoá theo global_page."""
from __future__ import annotations

from typing import Protocol


class Adapter(Protocol):
    source: str

    def read(self) -> tuple[dict, dict]:
        """Trả về (blocks_by_page, dims_by_page).

        - blocks_by_page: {global_page:int -> list[Block]}
        - dims_by_page:   {global_page:int -> (width:int, height:int)} theo hệ pixel của engine
        """
        ...
