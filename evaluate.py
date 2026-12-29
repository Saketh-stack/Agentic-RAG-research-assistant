from engine import research, Request
from statistics import mean
import json

cases = [
    ('Which project powers the library and what is its budget?', ['Orion','480,000']),
    ('Which project installed rainwater tanks and how many students?', ['Cedar','18 students']),
    ('Which project launched an electric shuttle and what award did it win?', ['Lumen','Clean Transit']),
    ('Which project supplies the greenhouse and what is its funding?', ['Cedar','210,000']),
    ('Which project installed rooftop panels and what prize did it win?', ['Orion','Green Roof Award']),
    ('Which project won the Blue Drop Award and what is its budget?', ['Cedar','210,000']),
    ('What is the Orion budget?', ['480,000']),
    ('How long are printed books borrowed for?', ['14 days'])
]

def evaluate():
    report = {}
    for mode in ['agent','baseline']:
        rows = []
        for q, expected in cases:
            out = research(Request(question=q), mode=='baseline')
            rows.append(dict(question=q,expected=expected,passed=all(w in out['answer'] for w in expected),
                             **{k:out[k] for k in ['answer','steps','tokens','cost','ms','retries']}))
        report[mode] = dict(multi_hop_accuracy=mean(int(x['passed']) for x in rows[:6]),
                            averages={k:mean(x[k] for x in rows) for k in ['steps','tokens','cost','ms','retries']},cases=rows)
    report['extra_cost_usd'] = report['agent']['averages']['cost']-report['baseline']['averages']['cost']
    return report

if __name__=='__main__':
    print(json.dumps(evaluate(),indent=2))
