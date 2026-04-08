from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class ChatHistory:
    max_turns: int = 10
    _messages: List[Dict[str, str]] = field(default_factory=list)

    def append(self, role: str, content: str) -> None:
        self._messages.append({"role": role, "content": content})
        keep = self.max_turns * 2
        if len(self._messages) > keep:
            self._messages = self._messages[-keep:]

    def get(self) -> List[Dict[str, str]]:
        return list(self._messages)

    def clear(self) -> None:
        self._messages.clear()

