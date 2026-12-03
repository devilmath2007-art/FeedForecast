"""Only synthetic metadata changes; source data/models/latest pointers are read-only."""
import copy,json,unittest,hashlib
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import create_app
from feedforecast import AnalysisService
from feedforecast.web_jobs import WebJobs
from feedforecast.web_freshness import compare
ROOT=Path(__file__).resolve().parents[2]
class FreshnessTests(unittest.TestCase):
    def setUp(self):
        self.current={'source_hashes':{'data/a.csv':'a'*64,'data/b.csv':'b'*64},'model_version':'model-new'}
        self.selected={'source_hashes':copy.deepcopy(self.current['source_hashes']),'model_version':'model-new','scope':{'is_partial':False},'state':'COMPLETED'}
    def test_same_full_and_partial_separate_without_mutation(self):
        before=copy.deepcopy(self.selected);r=compare(self.selected,self.current,True)
        self.assertEqual(r['state'],'SAME');self.assertEqual(r['stored_scope'],'FULL');self.assertEqual(r['view_scope'],'PARTIAL');self.assertFalse(r['latest_reference_updated']);self.assertEqual(self.selected,before)
        self.selected['scope']={'is_partial':True,'farm_id':'1234567890123456789'}
        r=compare(self.selected,self.current);self.assertEqual(r['state'],'SAME');self.assertEqual(r['stored_scope'],'PARTIAL');self.assertEqual(r['scope']['farm_id'],'1234567890123456789');self.assertFalse(r['latest_reference_updated'])
    def test_changed_data_or_model(self):
        self.selected['source_hashes']['data/a.csv']='c'*64
        r=compare(self.selected,self.current);self.assertEqual(r['data']['state'],'CHANGED');self.assertEqual(r['model']['state'],'SAME');self.assertEqual(r['state'],'CHANGED')
        self.selected['model_version']='model-old';self.assertEqual(compare(self.selected,self.current)['model']['state'],'CHANGED')
    def test_missing_partial_invalid_hashes_and_data_id_are_not_proof(self):
        for hashes in [{},{'data/a.csv':'a'*64},{'data/a.csv':'bad'}, {'unknown.csv':'c'*64}]:
            with self.subTest(hashes=hashes):
                self.selected['source_hashes']=hashes;self.selected['data_id']='same';self.assertEqual(compare(self.selected,self.current)['state'],'UNKNOWN')
    def test_unknown_model_or_current_data(self):
        self.selected['model_version']=None;self.assertEqual(compare(self.selected,self.current)['state'],'UNKNOWN')
        self.current={'model_error':'missing','data_error':'unreadable'};self.assertEqual(compare(self.selected,self.current)['state'],'UNKNOWN')
    def test_read_only_http_selected_result_is_reference_not_last_full(self):
        pointers=[ROOT/'data/processed_v4/date_rule_39_1/latest_forecast_39_1.json',ROOT/'data/processed_v4/inventory_stage_40/latest_run_v4.json']
        before={str(p):p.read_bytes() for p in pointers}
        self.selected.update(run_id='a'*32,scope={'is_partial':True,'product_id':'001'})
        with patch('feedforecast.web_freshness.current_evidence',return_value=self.current),patch.object(WebJobs,'info',return_value=self.selected),patch.object(WebJobs,'history',side_effect=AssertionError('must not pick last full')),patch.object(WebJobs,'submit',side_effect=AssertionError('no analysis')),patch.object(AnalysisService,'forecast_demand',side_effect=AssertionError('no inference')),patch.object(AnalysisService,'train_candidate',side_effect=AssertionError('no training')),TestClient(create_app()) as client:
            for kind in ['forecast','inventory','history']:
                response=client.get('/web-api/freshness',params={'kind':kind,'run_id':'a'*32});self.assertEqual(response.status_code,200,response.text);d=response.json();self.assertEqual(d['selected_id'],'a'*32);self.assertEqual(d['state'],'SAME');self.assertEqual(d['stored_scope'],'PARTIAL');self.assertFalse(d['latest_reference_updated'])
        for p in pointers:self.assertEqual(p.read_bytes(),before[str(p)])
    def test_legacy_missing_proof_remains_unknown_and_invalid_source_rejected(self):
        with patch('feedforecast.web_freshness.current_evidence',return_value=self.current),TestClient(create_app()) as client:
            response=client.get('/web-api/freshness',params={'kind':'forecast'});self.assertEqual(response.status_code,200);self.assertEqual(response.json()['data']['state'],'UNKNOWN')
            self.assertEqual(client.get('/web-api/freshness',params={'kind':'history','run_id':'archive_unknown'}).status_code,404)
            self.assertEqual(client.get('/web-api/freshness',params={'kind':'bad'}).status_code,422)
            self.assertEqual(client.get('/web-api/freshness',params={'kind':'history','run_id':'../bad'}).status_code,400)
if __name__=='__main__':unittest.main()
