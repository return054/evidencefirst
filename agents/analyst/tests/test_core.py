import sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from data_analyst.io import load_records
from data_analyst.profile import profile_records
from data_analyst.cleaning import clean_records
from data_analyst.analysis import numeric_summary, group_aggregate
from data_analyst.sync import compare_records, upsert_sqlite

class DataAnalystCoreTests(unittest.TestCase):
    def test_load_and_profile_inventory(self):
        p=ROOT/'cases/DA-002-inventory/data/inventory_v1.csv'
        records=load_records(p)
        self.assertEqual(len(records),3)
        profile=profile_records(records)
        self.assertEqual(profile['record_count'],3)
        self.assertEqual(profile['field_count'],4)

    def test_cleaning_does_not_mutate_input(self):
        raw=[{'sku':' A ','quantity':'2'}]
        cleaned,audit=clean_records(raw,trim_strings=True)
        self.assertEqual(raw[0]['sku'],' A ')
        self.assertEqual(cleaned[0]['sku'],'A')
        self.assertEqual(audit['trimmed_cells'],1)

    def test_numeric_summary(self):
        rows=[{'q':'2'},{'q':'4'},{'q':''},{'q':'bad'}]
        result=numeric_summary(rows,'q')
        self.assertEqual(result['count'],2)
        self.assertEqual(result['sum'],'6')
        self.assertEqual(result['missing_or_non_numeric'],2)

    def test_group_aggregate(self):
        rows=[{'p':'A','v':'2'},{'p':'A','v':'3'},{'p':'B','v':'7'}]
        result=group_aggregate(rows,group_by='p',value_field='v',operation='sum')
        self.assertEqual(result[0]['value'],'5')
        self.assertEqual(result[1]['value'],'7')

    def test_compare_records(self):
        old=[{'id':'1','v':1},{'id':'2','v':2},{'id':'3','v':3}]
        new=[{'id':'1','v':1},{'id':'2','v':5},{'id':'4','v':4}]
        result=compare_records(old,new,'id')
        self.assertEqual(result['counts'],{'added':1,'modified':1,'deleted':1,'unchanged':1})

    def test_duplicate_key_rejected(self):
        with self.assertRaises(ValueError):
            compare_records([], [{'id':'x'},{'id':'x'}], 'id')

    def test_sqlite_upsert_idempotent_and_update(self):
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/'test.db'
            first=upsert_sqlite(db,'inventory',[{'sku':'A','qty':1}],'sku','b1')
            self.assertEqual(first['counts']['added'],1)
            second=upsert_sqlite(db,'inventory',[{'sku':'A','qty':1}],'sku','b2')
            self.assertEqual(second['counts']['unchanged'],1)
            third=upsert_sqlite(db,'inventory',[{'sku':'A','qty':3}],'sku','b3')
            self.assertEqual(third['counts']['modified'],1)
            self.assertEqual(third['deleted_count'],0)

if __name__=='__main__':
    unittest.main()
