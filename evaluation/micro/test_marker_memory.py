"""Independent checks for the two marker snapshots."""
from collections import Counter
import unittest
from unittest.mock import patch

from evaluation.micro import marker_memory as m


class MarkerMemory(unittest.TestCase):
    def test_balanced(self):
        peers = set(m.two_fields.NAMES)
        for seed in m.SEEDS:
            orders = list(m.plan(seed,["a","b"]))
            self.assertEqual(orders,list(m.plan(seed,["b","a"])))
            for key in ("a","b"):
                rows = [order for k,order in orders if k==key]
                self.assertEqual(len(rows),len(peers))
                for row in rows:
                    self.assertEqual(set(row),peers)
                for column in zip(*rows,strict=True):
                    self.assertEqual(set(column),peers)

    def test_rollup(self):
        text = ("Rss: 36 kB\nPss: 21 kB\nPrivate_Clean: 4 kB\nPrivate_Dirty: 12 kB\n"
                "Shared_Clean: 12 kB\nShared_Dirty: 8 kB\nPss_Anon: 12 kB\n")
        self.assertEqual(m.read_sizes(text),[36,21,16])
        for bad in (text.replace("36","40"), text.replace("21 kB","21 MB"),
                    text.replace("Private_Dirty","Other"),text+"Pss: 21 kB\n"):
            with self.assertRaises(ValueError):
                m.read_sizes(bad)
        for bad in ([0,0,0],[24,10,12],[20,32,8],[3,True,0]):
            with self.assertRaises(ValueError):
                m.size_check(bad)

    def test_before_acknowledgement(self):
        events = []
        def ready(fd,code):
            events.append((fd,code))
        def snapshot(_):
            events.append("read")
            return [32,25,20]
        def go(fd,code):
            events.append((fd,code))
            return 1
        with patch.object(m.measure,"transfer",ready), patch.object(m.Path,"read_text",lambda _: ""), \
             patch.object(m,"read_sizes",snapshot), patch.object(m.os,"write",go):
            self.assertEqual(m.samples(1,2,3),[[32,25,20]]*2)
        self.assertEqual(events,[(2,b"R"),"read",(3,b"G"),(2,b"D"),"read",(3,b"G")])

    def test_archive(self):
        runs = m.load(m.HISTORY/"memory.xz")
        self.assertEqual(len(runs),2)
        for run in runs:
            lengths = Counter({name:len(rows) for name,rows in run["rows"].items()})
            self.assertEqual(sum(lengths.values()),1600)
            self.assertEqual(lengths["fields"],80)
        for stage in (0,1):
            for metric in range(3):
                self.assertEqual(sum(m.comparison(runs,"Prior",stage,metric,False)),304)
                self.assertEqual(sum(m.comparison(runs,"Prior",stage,metric,True)),16)
        runs[0]["rows"]["fields"][0][1].reverse()
        with self.assertRaisesRegex(ValueError,"changed samples"):
            m.replay(runs)
        runs[0]["stamp"]["samples"] = m.digest(m.canonical(runs[0]["rows"]))
        with self.assertRaisesRegex(ValueError,"wrong launch order"):
            m.replay(runs)

    def test_layout(self):
        from evaluation.micro.marker_layout import growth,reply_pages,verify

        cap = 1<<20
        self.assertEqual(reply_pages("Kern",cap,cap-16,4080),1)
        self.assertEqual(reply_pages("Kern",cap,cap-15,4080),0)
        self.assertEqual(reply_pages("Kern",cap,cap-15,4081),1)
        self.assertEqual(reply_pages("GCC",cap-144,cap,3936),1)
        self.assertEqual(reply_pages("Clang",cap-80,cap-79,8),0)
        self.assertEqual(reply_pages("Rust",cap,cap,65536),16)
        runs = m.load(m.HISTORY/"memory.xz")
        self.assertEqual(verify(runs),16000)
        changes = growth(runs)
        self.assertEqual(m.comparison(changes,"Prior",0,0,False),(0,304,0,0))
        self.assertEqual(m.comparison(changes,"Rust",0,0,False),(0,28,276,0))

    def test_completion(self):
        from statistics import median

        runs = m.load(m.HISTORY/"memory.xz")
        metrics = {
            "Kern": (4132,4132,4132),
            "Prior": (4132,4132,4132),
            "GCC": (5752,4208,4204),
            "Clang": (5748,4204,4200),
            "Rust": (6460,4569,4564),
        }
        rows = [row for run in runs for name in m.STUDIES if name!="fields"
                for row in m.medians(run,name,1).values()]
        self.assertEqual(len(rows),608)
        for peer,expected in metrics.items():
            values = zip(*(row[peer] for row in rows),strict=True)
            self.assertEqual(tuple(map(median,values)),expected)
        for i,minimum in enumerate((1612,68,64)):
            for peer in ("GCC","Clang","Rust"):
                diffs = [row[peer][i]-row["Kern"][i] for row in rows]
                self.assertGreaterEqual(min(diffs),minimum)
                if peer=="Clang":
                    self.assertEqual(min(diffs),minimum)
                self.assertEqual(m.comparison(runs,peer,0,i,False),(304,0,0,0))
                for stage in (0,1):
                    self.assertEqual(m.comparison(runs,peer,stage,i,True),(16,0,0,0))
