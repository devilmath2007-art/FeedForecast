"""Scoped lexical ID comparison and read-only HTTP regression."""
import csv
import io
import json
from tempfile import TemporaryDirectory
from feedforecast.web_result_store import WebResultStore
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import create_app
from feedforecast import AnalysisService
from feedforecast.web_research import id_matches

ROOT=Path(__file__).resolve().parents[2]
ITEM={'id':'research55_078'}

class IdTests(unittest.TestCase):
    def test_lexical_scope_and_precision(self):
        for value in ['0','1','1234567890123456789','9999999999999999999']:
            self.assertTrue(id_matches(ITEM,'product_id',value+'.0',value))
            self.assertTrue(id_matches(ITEM,'product_id',value,value+'.00'))
        for raw,value in [('001','1'),('001.0','1'),('1.0','001'),('1.1','1'),('1e0','1'),('+1','1'),(' 1','1'),(None,'0'),('','0'),('1234567890123456789.0','1234567890123456788')]:
            self.assertFalse(id_matches(ITEM,'product_id',raw,value))
        self.assertTrue(id_matches(ITEM,'product_id','001','001'))
        self.assertFalse(id_matches({'id':'other'},'product_id','1.0','1'))
        self.assertFalse(id_matches(ITEM,'farm_id','1.0','1'))
        self.assertFalse(id_matches(ITEM,'arm','1.0','1'))

    def test_csv_boundary_retains_null_zero_leading_zero_and_large_id(self):
        with TemporaryDirectory() as folder:
            root=Path(folder);(root/'web/catalog').mkdir(parents=True)
            columns=['business_id','product_id','value']
            descriptor=dict(id='research55_078',kind='csv',research55=True,path='fixture.csv',columns=columns,filter_support=['business_id','product_id'],data_version='TEST',title='fixture')
            (root/'web/catalog/datasets.json').write_text(json.dumps([descriptor]),encoding='utf-8')
            fixture='business_id,product_id,value\n1.0,001,\n1.0,1234567890123456789.0,0\n1.0,0.0,0.000\n'
            (root/'fixture.csv').write_text(fixture,encoding='utf-8');store=WebResultStore(root)
            rows=store.table('research55_078',business_id='1',all_rows=True)['rows']
            self.assertEqual(len(rows),3)
            self.assertIn({'business_id':'1.0','product_id':'001','value':None},rows)
            self.assertEqual(store.table('research55_078',product_id='1')['total'],0)
            row=store.table('research55_078',product_id='1234567890123456789')['rows'][0]
            self.assertEqual(row['product_id'],'1234567890123456789.0');self.assertEqual(row['value'],'0')
            self.assertEqual(store.table('research55_078',product_id='0')['rows'][0]['value'],'0.000')
            self.assertEqual((root/'fixture.csv').read_text(encoding='utf-8'),fixture)

    def test_all_54_original_rows_http_and_csv(self):
        path=ROOT/'data/processed_v4/date_rule_39_1/historical_paired_metrics_39_1.csv'
        original=path.read_bytes()
        with path.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
        products=[r for r in rows if r['scope']=='product']
        self.assertEqual(len(products),54)
        with patch.object(AnalysisService,'train_candidate',side_effect=AssertionError('no training')),patch.object(AnalysisService,'forecast_demand',side_effect=AssertionError('no prediction')),TestClient(create_app()) as client:
            for row in products:
                b=row['business_id'].split('.')[0];p=row['product_id'].split('.')[0]
                params=dict(scope='product',model=row['arm'],business_id=b,product_id=p)
                response=client.get('/web-api/table/research55_078',params=params)
                self.assertEqual(response.status_code,200,response.text)
                data=response.json();self.assertEqual(data['total'],1)
                self.assertEqual(data['rows'],[{k:(v if v else None) for k,v in row.items()}])
                response=client.get('/web-api/download/research55_078',params=params)
                self.assertEqual(response.status_code,200)
                self.assertEqual(list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig')))),[row])
                for single in [dict(scope='product',model=row['arm'],product_id=p),dict(scope='product',model=row['arm'],business_id=b)]:
                    response=client.get('/web-api/table/research55_078',params=single)
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(response.json()['total'],1 if 'product_id' in single else 9)
            for arm in ['A','B']:
                response=client.get('/web-api/table/research55_078',params=dict(scope='product',model=arm,page_size=100));self.assertEqual(response.json()['total'],27)
            for scope in ['product_macro_mean','all_product_cases_micro']:
                data=client.get('/web-api/table/research55_078',params=dict(scope=scope)).json()
                self.assertEqual(data['total'],2)
                self.assertTrue(all(r['business_id'] is None and r['product_id'] is None for r in data['rows']))
            for params in [dict(product_id='999'),dict(business_id='2',product_id='1'),dict(product_id='001'),dict(product_id='1234567890123456789'),dict(origin_date='1900-01-01')]:
                data=client.get('/web-api/table/research55_078',params=params).json();self.assertEqual(data['total'],0)
            data=client.get('/web-api/table/research55_078',params=dict(scope='origin_micro',origin_date='2025-12-15')).json()
            expected=[r for r in rows if r['scope']=='origin_micro' and r['origin_date']=='2025-12-15']
            self.assertEqual(len(expected),2);self.assertEqual(data['total'],len(expected))
        self.assertEqual(path.read_bytes(),original)

if __name__=='__main__':unittest.main()
