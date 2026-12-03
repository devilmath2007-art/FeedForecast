"""Isolated HTTP status fault; never starts inference or changes job files."""
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import create_app
from feedforecast.web_jobs import WebJobs
from feedforecast import AnalysisService
class StatusContract(unittest.TestCase):
    def test_status_500_then_completed_without_post_or_inference(self):
        fixture=dict(run_id='a'*32,state='COMPLETED',elapsed_seconds=26.2969938,scope={'is_partial':True},tables=[],operations=['forecast'])
        with patch.object(WebJobs,'info',side_effect=[RuntimeError('isolated transport fault'),fixture]),patch.object(WebJobs,'submit',side_effect=AssertionError('no submit')) as submit,patch.object(AnalysisService,'forecast_demand',side_effect=AssertionError('no inference')) as predict,patch.object(AnalysisService,'train_candidate',side_effect=AssertionError('no training')),TestClient(create_app(),raise_server_exceptions=False) as client:
            url='/web-api/execution/runs/'+'a'*32
            self.assertEqual(client.get(url).status_code,500)
            response=client.get(url);self.assertEqual(response.status_code,200);self.assertEqual(response.json(),fixture)
            submit.assert_not_called();predict.assert_not_called()
if __name__=='__main__':unittest.main()
