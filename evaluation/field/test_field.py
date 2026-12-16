import gzip
import json
import unittest
from collections import Counter

from . import volume
from .cases import CASES, GROUPS, LANGS, TASKS, fixtures
from .control import collect
from .report import HERE, SITE, flips, holm, replay, signs, source_counts
from .run import PHASES, example, schedule


class Field(unittest.TestCase):
    def test_sampling(self):
        self.assertEqual(len(GROUPS),8)
        self.assertEqual(Counter(TASKS.values()),{group:6 for group in GROUPS})
        for name in TASKS:
            data=fixtures(name)
            self.assertEqual(len(set(s for s,_ in data)), CASES)
            self.assertTrue(all(s.isascii() and 0<len(s)<=256 for s,_ in data))
            seen={example(name,"Single",b,k)[0][0] for k in (1,2) for b in range(PHASES["Single"])}
            self.assertEqual(seen,{s for s,_ in data})
        for phase,blocks in PHASES.items():
            for session in (1,2):
                rows=list(schedule(session,phase))
                self.assertEqual(len(rows),48*(blocks+1))
                positions=Counter()
                pairs=Counter()
                for task,block,order in rows:
                    self.assertCountEqual(order,LANGS)
                    if block<0:
                        continue
                    positions.update((task,i,l) for i,l in enumerate(order))
                    pairs.update((task,a,b) for a,b in zip(order,order[1:]))
                self.assertEqual(len(positions),48*36)
                self.assertEqual(len(pairs),48*30)
                self.assertEqual(set(positions.values()),{blocks//6})
                self.assertEqual(set(pairs.values()),{blocks//6})

    def test_extra_batches(self):
        with gzip.open(HERE/"run1.json.gz","rt") as f:
            main=json.load(f)
        with gzip.open(HERE/"volume1.json.gz","rt") as f:
            extra=json.load(f)
        self.assertEqual(len(extra["records"]),48*6*(volume.BLOCKS+1))
        extra["records"][0][-1]+=1
        with self.assertRaisesRegex(ValueError,"invalid large"):
            volume.replay(extra,main)
        extra["images"]["edit/Metal"]="bad hash"
        with self.assertRaisesRegex(ValueError,"executable"):
            volume.replay(extra,main)

    def test_controls(self):
        self.assertEqual(collect(),(SITE/"program-control.csv").read_bytes())
        self.assertEqual(signs([0,0]),1)
        self.assertEqual(signs([1,-1,0]),1)
        self.assertEqual(signs([1]*48),2**-47)
        self.assertEqual(flips([1]*8),1/128)
        self.assertEqual(flips([1,-1]),1)
        rows=[dict(p=p) for p in [.5,.01,.012]]
        holm(rows,"p")
        self.assertEqual([r["p_holm"] for r in rows],[.5,.03,.03])

    def test_reject_wrong_answer_and_reordered_trials(self):
        with gzip.open(HERE/"run1.json.gz","rt") as f:
            sample=json.load(f)
        rows=source_counts()
        trials=sample["records"]
        trials[0],trials[1]=trials[1],trials[0]
        with self.assertRaisesRegex(ValueError,"trial order"):
            replay(sample,1,rows)
        trials[0],trials[1]=trials[1],trials[0]
        next(r for r in trials if r[1]=="Startup")[-1]=1
        with self.assertRaisesRegex(ValueError,"disagrees"):
            replay(sample,1,rows)
