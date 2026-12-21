from __future__ import annotations
import argparse, json
from pathlib import Path
from .io import load_records
from .profile import profile_records, profile_to_markdown
from .analysis import numeric_summary, group_aggregate
from .sync import compare_records, upsert_sqlite
from .report import write_json, write_text

def _emit(payload, output=None):
    text=json.dumps(payload,ensure_ascii=False,indent=2,default=str)
    if output:
        write_text(output,text+"\n")
        print(f"Wrote: {output}")
    else:
        print(text)

def main(argv=None):
    parser=argparse.ArgumentParser(prog="data-analyst",description="Lightweight Data Analyst Agent starter CLI")
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("profile"); p.add_argument("source"); p.add_argument("--sheet"); p.add_argument("--output")
    a=sub.add_parser("analyze"); a.add_argument("source"); a.add_argument("--numeric-field"); a.add_argument("--group-by"); a.add_argument("--value-field"); a.add_argument("--operation",default="count",choices=["count","sum","mean","min","max"]); a.add_argument("--output")
    c=sub.add_parser("compare"); c.add_argument("old_source"); c.add_argument("new_source"); c.add_argument("--key-field",required=True); c.add_argument("--output")
    s=sub.add_parser("sync"); s.add_argument("source"); s.add_argument("--db",required=True); s.add_argument("--dataset-id",required=True); s.add_argument("--key-field",required=True); s.add_argument("--batch-id")
    args=parser.parse_args(argv)
    if args.command=="profile":
        records=load_records(args.source,args.sheet); profile=profile_records(records)
        payload={"source":str(args.source),**profile}
        if args.output and str(args.output).lower().endswith(".md"):
            write_text(args.output, f"# Source: {args.source}\n\n"+profile_to_markdown(profile)); print(f"Wrote: {args.output}")
        else: _emit(payload,args.output)
    elif args.command=="analyze":
        records=load_records(args.source)
        payload={"source":str(args.source),"record_count":len(records)}
        if args.numeric_field: payload["numeric_summary"]=numeric_summary(records,args.numeric_field)
        if args.group_by: payload["group_aggregate"]=group_aggregate(records,group_by=args.group_by,value_field=args.value_field,operation=args.operation)
        _emit(payload,args.output)
    elif args.command=="compare":
        old=load_records(args.old_source); new=load_records(args.new_source)
        payload={"old_source":args.old_source,"new_source":args.new_source,**compare_records(old,new,args.key_field)}
        _emit(payload,args.output)
    elif args.command=="sync":
        records=load_records(args.source)
        payload=upsert_sqlite(args.db,args.dataset_id,records,args.key_field,args.batch_id)
        _emit(payload)

if __name__=="__main__": main()
