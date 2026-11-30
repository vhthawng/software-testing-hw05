"""Create MSSV_Scenario_YYYYMMDD.js entry points without overwriting existing plans."""
import argparse
from datetime import datetime
from pathlib import Path
import re

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--student-id',required=True)
    parser.add_argument('--date',required=True,help='Actual run date, YYYYMMDD')
    parser.add_argument('--scenario', action='append', choices=['Load','Stress','Spike','Soak'], help='Repeat to select plans; default: Load, Stress, Spike')
    parser.add_argument('--student-name', default='')
    args=parser.parse_args()
    if not re.fullmatch(r'[0-9]{6,12}',args.student_id):raise ValueError('Invalid student ID')
    if not re.fullmatch(r'[0-9]{8}',args.date):raise ValueError('Invalid date')
    datetime.strptime(args.date,'%Y%m%d')
    directory=Path(__file__).resolve().parents[1]/'scripts'
    selected=args.scenario or ['Load','Stress','Spike']
    if len(selected)!=len(set(selected)):raise ValueError('Duplicate scenario')
    if '\n' in args.student_name or '\r' in args.student_name:raise ValueError('Invalid student name')
    targets=[(directory/f'{args.student_id}_{kind}_{args.date}.js',kind.lower()) for kind in selected]
    if any(path.exists() for path,_ in targets):raise ValueError('Named plan already exists; refusing overwrite')
    for path,kind in targets:
        author=f'// Student: {args.student_id} — {args.student_name}\n' if args.student_name else ''
        path.write_text(author+f"export {{default,options,setup,handleSummary}} from './{kind}.js';\n",encoding='utf-8')
        print(path)

if __name__=='__main__':main()
