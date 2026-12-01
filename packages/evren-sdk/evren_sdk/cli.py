"""Command-line interface for evren-sdk (`evren-cli`)."""

from __future__ import annotations

import argparse
import asyncio
import json

from .client import EvrenClient
from .config import EvrenConfig
from .taxonomy import list_domain_labels


async def _run(args: argparse.Namespace) -> int:
    cfg = EvrenConfig.from_env()
    if args.demo:
        cfg.demo_mode = True
    client = EvrenClient(config=cfg)

    if args.cmd == "status":
        q = await client.llm.quota()
        t = await client.llm.terms_status()
        print(json.dumps({"demo_mode": cfg.demo_mode, "quota": q, "terms": t}, ensure_ascii=False, indent=2))
    elif args.cmd == "models":
        models = await client.llm.list_models()
        for m in models:
            print(f"- {m['id']} ({m.get('category', 'N/A')}, ctx={m.get('context_length', '?')})")
    elif args.cmd == "taxonomy":
        for dom in ["pcb", "isg", "yangin", "saha"]:
            specs = list_domain_labels(dom)
            print(f"[{dom.upper()}] " + ", ".join(f"{s.tr_key} ({s.display_tr})" for s in specs))
    elif args.cmd == "demo-check":
        emb = await client.rag.embed(["Baretsiz çalışan güvenlik ihlali"])
        verdict = await client.decision.classify("baretsiz calisan tespit edildi")
        wav = await client.audio.speak("Kritik uyarı: Baretsiz çalışan tespit edildi.")
        print(
            json.dumps(
                {
                    "embedding_dims": len(emb[0]),
                    "decision": verdict,
                    "wav_bytes": len(wav),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evren-cli", description="EVREN Platform CLI")
    parser.add_argument("--demo", action="store_true", help="Force offline demo mode (0 CR)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="Show quota and terms status")
    sub.add_parser("models", help="List available EVREN LLM/VLM/Audio models")
    sub.add_parser("taxonomy", help="Print standard Turkish vision label taxonomy")
    sub.add_parser("demo-check", help="Run offline end-to-end SDK smoke test")
    args = parser.parse_args(argv)
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())
