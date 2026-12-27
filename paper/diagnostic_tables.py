"""Typeset route and noise tables from the CSV and JSON records. No external packages."""
import csv,json
from pathlib import Path
D=Path(__file__).resolve().parent
T=D.parent/'matched'/'tables'
def estimate(x):
    a,b=x['interval']
    return f"${x['pp']:+.2f}$ & $[{a:+.2f},{b:+.2f}]$"
def lines(filename, rows):
    (D/filename).write_text('\n'.join(rows)+'\n',encoding='utf-8',newline='\n')
def main():
    results=json.loads((T/'extra.json').read_bytes())['results']
    entries=[]
    for t,label in [('peg','Insertion'),('tool','Retrieval')]:
        if t=='tool':entries.append(r'\midrule')
        for source in ('random','blind','score','trace'):
            a=results[t][source]
            assert a['n']==384
            base=estimate(a['vs_random_after']) if source!='random' else r'--- & ---'
            entries.append(' & '.join([label if source=='random' else '',source.title(),
                str(a['before']),str(a['after']),estimate(a['tuned']),base])+r'\\')
    lines('pilot_rows.tex',entries)
    with (T/'sensing.csv').open(newline='',encoding='utf8') as f:
        obs={(r['task'],r['method'],r['clearance_mm'],int(r['sd_mm']),int(r['median'])):r for r in csv.DictReader(f)}
    assert len(obs)==66
    def cell(k):
        r=obs[k]
        assert int(r['n'])==64 and not int(r['missing_success'])
        assert sum(int(r[q]) for q in ['success','missing','seen_failed'])==64
        return r['success']+r'\,/\, '+r['missing']
    entries=[]
    for t,label in [('peg','Insertion'),('tool','Retrieval')]:
        if t=='tool':entries.append(r'\midrule')
        for sd in [0,1,2,3,5]:
            row=[label if sd==0 else '',str(sd)]
            row.extend(cell((t,m,'3' if t=='peg' else '',sd,a)) for m in ['uniform','fixed','calibrated'] for a in [0,1])
            entries.append(' & '.join(row)+r'\\')
    lines('sensor_rows.tex',entries)
    cost=json.loads((T/'ledger.json').read_bytes())
    extra=json.loads((T/'extra.json').read_bytes())['total']
    assert cost['experimental_subtotal']==111152+18620+4848+extra['sensor_calls']
    assert 699456+144+cost['experimental_subtotal']==cost['metered_simulator_executions']
    charger=json.loads((D.parent/'transfer/tables/results.json').read_bytes())
    assert charger['study_total']==cost['metered_simulator_executions']+charger['counts']['physical_total']
    lines('new_cost_rows.tex',[
        'Depth and socket changes & '+format(extra['sensor_calls'],',')+r'\\',
        'Two-pin connector including development and replays & '+format(charger['counts']['physical_total'],',')+r'\\',r'\midrule',
        'Total recorded executions & '+format(charger['study_total'],',')+r'\\'])
if __name__=='__main__':main()

