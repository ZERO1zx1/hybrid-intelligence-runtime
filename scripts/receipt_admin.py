"""Local receipt snapshot and retention commands."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import operations

def main():
    p=argparse.ArgumentParser()
    subs=p.add_subparsers(dest="command",required=True)
    subs.add_parser("backup").add_argument("destination",type=Path)
    restore=subs.add_parser("restore")
    restore.add_argument("source",type=Path)
    restore.add_argument("destination",type=Path)
    export=subs.add_parser("export")
    export.add_argument("--after",type=int,default=0)
    export.add_argument("--limit",type=int,default=100)
    retention=subs.add_parser("retention")
    retention.add_argument("before")
    retention.add_argument("--apply",action="store_true")
    args=p.parse_args()
    if args.command=="backup":
        operations.backup(args.destination)
    elif args.command=="restore":
        operations.restore(args.source,args.destination)
    elif args.command=="export":
        print(json.dumps(operations.export_receipts(args.after,args.limit),ensure_ascii=False))
    else:
        print(json.dumps({"count":operations.retention(args.before,apply=args.apply),"applied":args.apply}))

if __name__=="__main__":
    main()
