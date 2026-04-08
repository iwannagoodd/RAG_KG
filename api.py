from __future__ import annotations

from typing import Any, AsyncIterator, Iterator, Optional

from langchain_community.chat_models import ChatZhipuAI
from langchain_community.chat_models.tongyi import ChatTongyi
from langchain_openai.chat_models import ChatOpenAI
try:
    from streamlit.runtime.uploaded_file_manager import UploadedFile
except Exception:  # pragma: no cover - optional dependency fallback
    class UploadedFile:  # type: ignore[override]
        pass

from audio import Audio
from config import openai_config, tongyi_config, zhipu_config

_kgb_rag: Optional[Any] = None
_kgb_init_error: Optional[str] = None
_current_llm = None
audio = Audio()


def _get_kgb_rag() -> Optional[Any]:
    global _kgb_rag, _kgb_init_error
    if _kgb_rag is not None:
        return _kgb_rag
    if _kgb_init_error is not None:
        return None
    try:
        from KGB_RAG import KGB_RAG

        _kgb_rag = KGB_RAG()
        return _kgb_rag
    except Exception as exc:  # pragma: no cover - defensive fallback for runtime env
        _kgb_init_error = str(exc)
        return None


def _build_default_llm():
    # Prefer OpenAI-compatible endpoint for local deployment.
    if openai_config.OPENAI_API_KEY and openai_config.base_url:
        return ChatOpenAI(
            model=openai_config.model,
            api_key=openai_config.OPENAI_API_KEY,
            base_url=openai_config.base_url,
        )
    if tongyi_config.DASHSCOPE_API_KEY:
        return ChatTongyi(api_key=tongyi_config.DASHSCOPE_API_KEY)
    if zhipu_config.ZHIPU_API_KEY:
        return ChatZhipuAI(model="glm-4", api_key=zhipu_config.ZHIPU_API_KEY)
    return None


def _get_current_llm():
    global _current_llm
    if _current_llm is None:
        _current_llm = _build_default_llm()
    return _current_llm


def _fallback_chat(query: str) -> str:
    llm = _get_current_llm()
    if llm is None:
        return (
            "当前未连接知识图谱，且未配置可用的 LLM。"
            "请先配置 `.env` 中的 `NEO4J_*` 或 `OPENAI_API_*`。"
        )
    try:
        return llm.invoke(query).content
    except Exception as exc:  # pragma: no cover - runtime network/API errors
        return f"模型调用失败：{exc}"


def chat(query: str):
    """对话接口（非流式）。"""
    rag = _get_kgb_rag()
    if rag is None:
        return _fallback_chat(query)
    return rag.chat(query=query, stream="no")


def chat_stream(query: str) -> Iterator[str]:
    """对话接口（同步流式）。"""
    rag = _get_kgb_rag()
    if rag is None:
        yield _fallback_chat(query)
        return

    result = rag.chat(query=query, stream="stream")
    if isinstance(result, str):
        yield result
        return
    for chunk in result:
        if hasattr(chunk, "content"):
            yield chunk.content
        else:
            yield str(chunk)


def chat_astream(query: str) -> AsyncIterator[str]:
    """对话接口（异步流式）。"""

    async def generation():
        rag = _get_kgb_rag()
        if rag is None:
            yield _fallback_chat(query)
            return
        astream = rag.chat(query=query, stream="astream")
        if isinstance(astream, str):
            yield astream
            return
        async for chunk in astream:
            if hasattr(chunk, "content"):
                yield chunk.content
            else:
                yield str(chunk)

    return generation()


def save_history(query: str, answer: str):
    """保存对话历史。"""
    rag = _get_kgb_rag()
    if rag is not None:
        rag.save_history(query, answer)


def refresh_history(k: int):
    """刷新对话历史窗口。"""
    rag = _get_kgb_rag()
    if rag is not None:
        rag.refresh_history(k=k)


def start_audio():
    """开始语音识别。"""
    audio.start()


def stop_audio():
    """停止语音识别。"""
    return audio.stop()


def change_model(model: str):
    """切换模型。"""
    global _current_llm
    if model == "qwen":
        llm = ChatTongyi(api_key=tongyi_config.DASHSCOPE_API_KEY)
    elif model in ["gpt-4", "gpt-4o", "gpt-3.5-turbo"]:
        llm = ChatOpenAI(
            model=model,
            api_key=openai_config.OPENAI_API_KEY,
            base_url=openai_config.base_url,
        )
    elif model == "glm-4":
        llm = ChatZhipuAI(model="glm-4", api_key=zhipu_config.ZHIPU_API_KEY)
    else:
        llm = _build_default_llm()

    _current_llm = llm
    rag = _get_kgb_rag()
    if rag is not None and llm is not None:
        rag.change_model(llm=llm)


def change_limit(limit: int):
    """修改 cypher 查询 limit。"""
    rag = _get_kgb_rag()
    if rag is not None:
        rag.change_limit(limit=limit)


def analyze_image(image: UploadedFile, text: str, model: str = None):
    """图像分析接口。"""
    import image_analyze.openai
    if model == "tongyi":
        import image_analyze.tongyi
        return image_analyze.tongyi.analyze_image(image, text)
    if model == "zhipu":
        import image_analyze.zhipu
        return image_analyze.zhipu.analyze_image(image, text)
    return image_analyze.openai.analyze_image(image, text)
