"""Look inside your checkpoint database in MongoDB: what a checkpointer actually stores.

    python -m kavericode.mongo_peek                 collections, and checkpoints per thread
    python -m kavericode.mongo_peek --thread main   one checkpoint document of that thread, field by field
"""
import argparse
import sys

from .config import get_settings


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    p = argparse.ArgumentParser(prog="kavericode.mongo_peek")
    p.add_argument("--thread", help="show the newest checkpoint document of this thread")
    args = p.parse_args(argv)
    settings = get_settings()
    if not settings.mongodb_uri:
        raise SystemExit("MONGODB_URI is not set in the labs' .env (your trainer has it).")
    from pymongo import MongoClient

    db = MongoClient(settings.mongodb_uri, appname="kavericode-peek", serverSelectionTimeoutMS=10000)[settings.mongodb_db]
    print(f"Database {settings.mongodb_db}")
    for name in sorted(db.list_collection_names()):
        print(f"  collection {name:<18} {db[name].estimated_document_count():>6} documents")
    pipeline = [{"$group": {"_id": "$thread_id", "checkpoints": {"$sum": 1}}}, {"$sort": {"_id": 1}}]
    print("\n  thread                checkpoints")
    for row in db["checkpoints"].aggregate(pipeline):
        print(f"  {row['_id']:<22}{row['checkpoints']:>11}")
    if args.thread:
        doc = db["checkpoints"].find_one({"thread_id": args.thread}, sort=[("checkpoint_id", -1)])
        if doc is None:
            print(f"\nNo checkpoints for thread {args.thread!r}.")
            return 1
        from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

        serde = JsonPlusSerializer()

        def readable(v):
            if isinstance(v, list) and len(v) == 2 and isinstance(v[1], (bytes, bytearray)):  # [type, bytes]: decode it
                return serde.loads_typed((v[0], bytes(v[1])))
            return v

        print(f"\nNewest checkpoint document of thread {args.thread!r}:")
        for key, value in doc.items():
            if isinstance(value, (bytes, bytearray)):
                shown = f"<{len(value):,} bytes: the whole graph state, serialized with {doc.get('type', '?')}>"
            elif isinstance(value, dict):
                shown = {k: readable(v) for k, v in value.items()}
            else:
                shown = value
            print(f"  {key:<22} {shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
