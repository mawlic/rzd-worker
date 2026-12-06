import datetime
import ssl
import unittest
from unittest.mock import patch

from hermes_plugin import tools


class DirectSearchTests(unittest.TestCase):
    def test_normalizes_and_calls_direct_fetch(self):
        params = {"origin": "Москва", "destination": "Тверь", "departure_date": (datetime.date.today() + datetime.timedelta(days=1)).isoformat()}
        expected = {"booking_performed": False, "trains": []}
        with patch.object(tools.remote_worker, "search", return_value=expected) as search:
            with patch.dict("os.environ", {"RZD_CA_FILE": ""}):
                result = tools.search_trains(params)
        self.assertEqual(result, expected)
        self.assertEqual(search.call_args.args[0]["adults"], 1)
        context = search.call_args.kwargs["get_json"].keywords["context"]
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_scope_certificate_to_worker_context(self):
        with patch.object(tools.ssl, "create_default_context") as ctx, patch.object(tools.remote_worker, "search") as search:
            with patch.dict("os.environ", {"RZD_CA_FILE": "/fixture/ca.pem"}):
                tools._direct_fetch({})
        ctx.assert_called_once_with(cafile="/fixture/ca.pem")
        self.assertIs(search.call_args.kwargs["get_json"].keywords["context"], ctx.return_value)

    def test_invalid_input_does_not_search(self):
        with patch.object(tools.remote_worker, "search") as search:
            with self.assertRaises(tools.RzdInputError):
                tools.search_trains({})
        search.assert_not_called()
