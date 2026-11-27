"""OpenTelemetry spans, optional Langfuse export; no secret payloads logged."""
from __future__ import annotations
from contextlib import contextmanager, nullcontext


def setup_telemetry(console: bool):
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry import trace
    provider = TracerProvider()
    if console:
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    try:
        trace.set_tracer_provider(provider)
    except Exception:
        pass
    import os
    if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
        # Current Langfuse SDK exports its own OTel spans; no payload/secret capture.
        try:
            from langfuse import get_client
            get_client()
        except ImportError:
            pass


@contextmanager
def span(operation: str, **attributes):
    from opentelemetry import trace
    tracer = trace.get_tracer("ai-software-engineering-agent")
    with tracer.start_as_current_span(operation) as active:
        for key, value in attributes.items():
            active.set_attribute(key, value)
        # Wrap stage in an optional Langfuse observation. Never submit prompts,
        # repository source or credentials as telemetry attributes.
        import os
        langfuse_scope = nullcontext()
        if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
            try:
                from langfuse import get_client
                langfuse_scope = get_client().start_as_current_observation(name=operation, as_type="span")
            except Exception:
                langfuse_scope = nullcontext()
        with langfuse_scope:
            yield
