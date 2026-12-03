"""Saved graph, glossary, forecast source contracts; no model/research execution."""
import csv,json,hashlib,unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import create_app
from feedforecast import AnalysisService
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/web_visual_stage_60_4'
class VisualContracts(unittest.TestCase):
    def test_five_corrected_files_source_and_registry(self):
        manifest=json.loads((OUT/'correction_manifest.json').read_text(encoding='utf-8'))
        with (ROOT/manifest['source']).open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
        self.assertEqual(len(manifest['figures']),5)
        for r in manifest['figures']:
            self.assertEqual(hashlib.sha256((ROOT/r['original']).read_bytes()).hexdigest(),r['original_sha256'])
            self.assertEqual(hashlib.sha256((ROOT/r['corrected']).read_bytes()).hexdigest(),r['corrected_sha256'])
            for arm in ['A','B']:
                self.assertEqual(r['values'][arm],[next(x[r['metric']] for x in rows if x['scope']==r['scope'] and x['arm']==arm and x['validation_month']==m) for m in r['months']])
            self.assertEqual(r['legend'],{'A':'#1f77b4','B':'#ff7f0e','zero_line':'excluded'})
        for file in ['web/catalog/datasets.json','web/catalog/graph_gallery.json']:
            original=json.loads((OUT/'backup'/file).read_text(encoding='utf-8'));current=json.loads((ROOT/file).read_text(encoding='utf-8'))
            self.assertEqual(len(original),len(current));changed=[(a,b) for a,b in zip(original,current) if a!=b];self.assertEqual(len(changed),5)
            for a,b in changed:self.assertEqual(a['path'],b['original_path']);self.assertTrue(b['path'].startswith('data/processed_v4/web_visual_stage_60_4/figures/'))

    def test_corrected_http_png_and_downloads(self):
        with TestClient(create_app()) as client:
            registry=json.loads((ROOT/'web/catalog/datasets.json').read_text(encoding='utf-8'))
            for item in [r for r in registry if r.get('original_path')]:
                for suffix in ['?revision=60-4','?revision=60-4&download=true']:
                    response=client.get('/web-api/graph/'+item['id']+suffix);self.assertEqual(response.status_code,200);self.assertEqual(response.content,(ROOT/item['path']).read_bytes())

    def test_glossary_only_four_contextual_definitions_changed(self):
        old=json.loads((OUT/'backup/web/glossary/terms_ko.json').read_text(encoding='utf-8'));new=json.loads((ROOT/'web/glossary/terms_ko.json').read_text(encoding='utf-8'));changed=[b for a,b in zip(old,new) if a!=b]
        self.assertEqual({r['term_id'] for r in changed},{'safety-stock','shortage','unmet-demand','partial'})
        for r in changed:self.assertIn('현재 선택한 사업자·상품·시나리오',r['formula']);self.assertNotIn('BASE',r['formula'])

    def test_dashboard_m07_saved_scope_date_and_quantities_match(self):
        with patch.object(AnalysisService,'forecast_demand',side_effect=AssertionError('no inference')),patch.object(AnalysisService,'train_candidate',side_effect=AssertionError('no training')),TestClient(create_app()) as client:
            for params in [{},{'business_id':'1'},{'business_id':'2','product_id':'10'}]:
                dash=client.get('/web-api/dashboard',params=params).json();forecast=client.get('/web-api/forecast/view',params={**params,'run_id':'legacy','horizon':'7'}).json()
                self.assertEqual(dash['forecast_base_date'],forecast['metadata']['forecast_base_date']);self.assertEqual(dash['forecast_run_id'],forecast['metadata']['run_id']);self.assertEqual(dash['model_version'],forecast['metadata']['model_version'])
                self.assertLess(abs(Decimal(dash['metrics']['predicted_7d_kg'])-Decimal(forecast['total_kg'])),Decimal('0.000000001'));self.assertEqual(len(forecast['daily']),7)
if __name__=='__main__':unittest.main()
