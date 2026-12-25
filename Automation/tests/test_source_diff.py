# SPDX-FileCopyrightText: 2026 Nextcloud GmbH and Nextcloud contributors
# SPDX-License-Identifier: LGPL-3.0-or-later

import base64
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from detect_capability_drift import CapabilitySyncError, ChangedFile, source_diff


class SourceDiffTests(unittest.TestCase):
    @patch("detect_capability_drift.api_request")
    def test_fetches_only_changed_blobs_with_the_runner_token(self, request):
        before = {"removed": "a", "modified": "b", "unrelated": "c"}
        after = {"modified": "d", "added": "e", "unrelated": "f"}
        changes = [
            ChangedFile("removed", "removed", None),
            ChangedFile("modified", "modified", None),
            ChangedFile("added", "added", None),
        ]
        request.side_effect = [
            {"encoding": "base64", "content": base64.b64encode(content).decode()}
            for content in [b"removed", b"old\n", b"new\n", b"added"]
        ]

        result = source_diff("https://api.github.com", "nextcloud/server", "test", changes, before, after)

        self.assertEqual(
            [call.args for call in request.call_args_list],
            [("https://api.github.com", f"repos/nextcloud/server/git/blobs/{sha}", "test") for sha in "abde"],
        )
        self.assertIn("-removed\n", result)
        self.assertIn("-old\n+new\n", result)
        self.assertIn("+added\n", result)
        self.assertIn("+++ b/modified", result)

    @patch("detect_capability_drift.api_request")
    def test_no_changes_need_no_requests(self, request):
        self.assertEqual(source_diff("https://api.github.com", "nextcloud/server", None, [], {}, {}), "")
        request.assert_not_called()

    @patch("detect_capability_drift.api_request")
    def test_rejects_incomplete_source_data(self, request):
        changes = [ChangedFile("added", "added", None)]
        for response in [{}, {"encoding": "base64", "content": "!!!"}]:
            with self.subTest(response=response), self.assertRaises(CapabilitySyncError):
                request.return_value = response
                source_diff("https://api.github.com", "nextcloud/server", None, changes, {}, {"added": "a"})
