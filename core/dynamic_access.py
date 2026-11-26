"""动态访问控制存储：群内指令添加的白名单持久化。

与 WebUI 配置（config.access_control）区分：
- WebUI 配置：只读，由 WebUI 管理，重启后恢复 WebUI 中的值
- 动态存储：data 目录下的 dynamic_access.json，插件运行期通过指令修改，
  重启后仍然保留

设计说明：
- 写路径（add/remove）是异步的：加锁 + 原子替换写文件，同时更新内存快照
- 读路径（snapshot）是同步的：_is_allowed 是同步方法，直接读内存快照，
  避免把 18 处调用点全部改成 async
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import aiofiles


class DynamicAccessStore:
    """动态白名单/黑名单存储。当前仅实现白名单（whitelist_users）。"""

    def __init__(self, data_dir: Path):
        self.path = Path(data_dir) / "dynamic_access.json"
        self._lock = asyncio.Lock()
        self._whitelist: set[str] = set()

    async def load(self) -> None:
        """启动时从文件加载到内存。文件不存在/损坏时静默使用空名单。"""
        if not self.path.exists():
            return
        try:
            async with aiofiles.open(self.path, encoding="utf-8") as f:
                raw = await f.read()
            data = json.loads(raw)
        except Exception:
            data = {}
        users = data.get("whitelist_users", []) if isinstance(data, dict) else []
        self._whitelist = {str(x).strip() for x in users if str(x).strip()}

    async def _persist(self) -> None:
        """把内存快照原子写入文件（tmp + replace）。"""
        tmp_path = self.path.with_suffix(f"{self.path.suffix}.tmp")
        payload = {"whitelist_users": sorted(self._whitelist)}
        async with aiofiles.open(tmp_path, "w", encoding="utf-8") as f:
            await f.write(json.dumps(payload, ensure_ascii=False, indent=2))
        await asyncio.to_thread(tmp_path.replace, self.path)

    def snapshot(self) -> set[str]:
        """同步返回当前动态白名单快照（供 _is_allowed 判断使用）。"""
        return set(self._whitelist)

    async def add_whitelist_user(self, user_id: str) -> bool:
        """添加白名单用户。返回 True 表示本次确实新增。"""
        user_id = (user_id or "").strip()
        if not user_id:
            return False
        async with self._lock:
            if user_id in self._whitelist:
                return False
            self._whitelist.add(user_id)
            await self._persist()
        return True

    async def remove_whitelist_user(self, user_id: str) -> bool:
        """移除白名单用户。返回 True 表示本次确实移除。"""
        user_id = (user_id or "").strip()
        if not user_id:
            return False
        async with self._lock:
            if user_id not in self._whitelist:
                return False
            self._whitelist.discard(user_id)
            await self._persist()
        return True
