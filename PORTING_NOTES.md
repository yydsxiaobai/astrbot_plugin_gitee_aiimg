# 白名单补丁说明（移植自 astrbot_plugin_gitee_aiimgtest v4.3.0 分支）

本目录 = 上游 muyouzhi6/astrbot_plugin_gitee_aiimg v5.7.9 原样代码 + 白名单/黑名单访问控制补丁。

## 新增文件
- `core/dynamic_access.py`：`DynamicAccessStore`，动态白名单持久化到 `<data_dir>/dynamic_access.json`（加锁 + tmp replace 原子写，读路径同步 snapshot）。

## main.py 改动（全部为插入，无删改上游逻辑）
1. `from .core.dynamic_access import DynamicAccessStore`
2. 模块级常量 `_WHITELIST_UID_RE`、`_WHITELIST_HELP`
3. `__init__` 末尾 `self.dyn_access = DynamicAccessStore(self.data_dir)`
4. `initialize` 中 `self.dyn_access = DynamicAccessStore(self.data_dir)` + `await self.dyn_access.load()`
5. 内部方法区新增 `_get_access_conf` / `_normalize_id_list` / `_access_identities` / `_is_allowed` / `_access_block_message` / `_suppress_image_tools` / `_deny_access`
6. LLM 工具段之前新增「群内白名单管理」段：`whitelist_command`（`/whitelist`、`/白名单`）+ `whitelist_regex_fallback`（`whitelist+QQ` / `whitelist-QQ` 无空格写法）+ `_extract_whitelist_rest` + `_whitelist_handle`
7. 30 个入口首行插入 `_is_allowed` 校验：
   - 21 个指令 handler（含 regex 兜底）拦下后回复拦截文案，5 个 regex 兜底额外 `event.stop_event()`
   - 7 个 LLM 工具返回 `Access denied` 文本结果，让模型知道不该再调
   - 2 个 `on_llm_request` 注入钩子（后台任务摘要 / 人物目录）静默把本插件 7 个图像工具从 `req.func_tool` 里摘掉，避免无权限用户借模型之手出图，也不给用户刷屏

## 覆盖范围
文生图 / 文生图预设 / aiimg / 批量 / aiedit / 重发图片 / 改图兜底 / 预设兜底 / 自拍 / 自拍兜底 / 自拍参考 / 自拍参考兜底 / 视频 / 视频兜底 / 形象 / 人物 / 换形象 / 4 个预设列表与改图帮助 / 7 个 LLM 工具 / 2 个 LLM 请求注入。

## _conf_schema.json
顶层新增 `access_control`（whitelist_enabled / whitelist_users / whitelist_groups / blacklist_enabled / blacklist_users / blacklist_groups / admin_users / block_message / silent_block），默认全部关闭，行为与旧版一致。

## 与旧 R1 的差异
- 未移植 R1 在 `core/provider_registry.py` 里硬编码的 Google API Key，上游占位符 `[REMOVED_GOOGLE_API_KEY]` 保持原样；需要该后端时在 WebUI 填自己的 Key。
- `metadata.yaml` 保持上游 `name: astrbot_plugin_gitee_aiimg` / `version: v5.7.9`，可直接覆盖安装；data 目录沿用原名，旧 `dynamic_access.json` 若在原插件 data 目录内可直接复用。
