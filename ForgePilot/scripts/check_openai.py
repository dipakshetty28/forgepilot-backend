"""Small live OpenAI health check; requires your local OPENAI_API_KEY and may incur minimal API cost."""
import sys
from app.config import Settings

def main():
    cfg=Settings()
    if not cfg.openai_key:
        print("OPENAI_API_KEY missing. Configure the local .env file.")
        return 2
    try:
        from openai import OpenAI
        result=OpenAI(api_key=cfg.openai_key,timeout=25,max_retries=0).responses.create(
            model=cfg.openai_model,
            input="Return the word READY and nothing else.",
            max_output_tokens=16,
        )
        print("OpenAI API connected; model:",cfg.openai_model, "output:", (result.output_text or "").strip()[:60])
        return 0
    except Exception as exc:
        print("OpenAI check failed:",type(exc).__name__, "- verify key, model and billing/access")
        return 1

if __name__=='__main__':
    sys.exit(main())
