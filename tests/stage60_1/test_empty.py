"""Read-only web response contract: valid empty selection is not a resource/input failure."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import create_app
from feedforecast import AnalysisService

ROOT = Path(__file__).resolve().parents[2]

class EmptyContractTests(unittest.TestCase):
    def test_empty_errors_and_existing_openapi(self):
        with patch.object(AnalysisService, 'train_candidate', side_effect=AssertionError('no training')), patch.object(AnalysisService, 'forecast_demand', side_effect=AssertionError('no prediction')), TestClient(create_app()) as client:
            response = client.get('/web-api/basic/plot/timeline', params=dict(dataset_id='basic_monthly', business_id='1', product_id='1', date_from='2026-11-10', date_to='2026-11-20'))
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json()['code'], 'EMPTY_RESULT')
            self.assertEqual(response.json()['state'], 'EMPTY')
            for url, params, status in [
                ('/web-api/basic/plot/timeline', dict(date_from='2026-11-21', date_to='2021-11-22'), 400),
                ('/web-api/basic/plot/timeline', dict(business_id='999'), 404),
                ('/web-api/basic/plot/weekday', dict(farm_id='1'), 400),
                ('/web-api/document/unknown', {}, 404),
            ]:
                response = client.get(url, params=params)
                self.assertEqual(response.status_code, status)
                self.assertNotEqual(response.json().get('code'), 'EMPTY_RESULT')
            response = client.get('/web-api/research/plot/research55_022', params=dict(model='UNKNOWN', scope='product_macro_mean'))
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json()['code'], 'EMPTY_RESULT')
            expected = json.loads((ROOT/'data/processed_v4/api_documentation_stage_45/openapi_45.json').read_text(encoding='utf-8'))
            self.assertEqual(client.get('/openapi.json').json(), expected)

if __name__ == '__main__':
    unittest.main()
