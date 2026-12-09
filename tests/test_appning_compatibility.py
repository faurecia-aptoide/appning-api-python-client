#!/usr/bin/env python
#
# Copyright 2026 Appning Lda. All Rights Reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Checks the README's oneTimeProducts compatibility table.

The bundled Android Publisher discovery document exposes operations that
Appning does not implement. README.md lists them with their support status.
These tests fail if that table and the discovery document disagree.
"""

from __future__ import absolute_import

import json
import os
import re
import unittest

from googleapiclient.discovery_cache import get_static_doc

# Every operation the bundled discovery document exposes under
# monetization.onetimeproducts, as dotted paths relative to that resource.
# To regenerate, print sorted(_discovery_operations()).
EXPECTED_OPERATIONS = frozenset(
    {
        "batchDelete",
        "batchGet",
        "batchUpdate",
        "delete",
        "get",
        "list",
        "patch",
        "purchaseOptions.batchDelete",
        "purchaseOptions.batchUpdateStates",
        "purchaseOptions.offers.activate",
        "purchaseOptions.offers.batchDelete",
        "purchaseOptions.offers.batchGet",
        "purchaseOptions.offers.batchUpdate",
        "purchaseOptions.offers.batchUpdateStates",
        "purchaseOptions.offers.cancel",
        "purchaseOptions.offers.deactivate",
        "purchaseOptions.offers.list",
    }
)

# The operations Appning implements.
SUPPORTED_OPERATIONS = frozenset({"batchUpdate"})

README_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "README.md"
)

# The README table sits between these markers.
TABLE_BEGIN = "<!-- BEGIN onetimeproducts-compat -->"
TABLE_END = "<!-- END onetimeproducts-compat -->"


def _discovery_operations():
    """Return every operation under monetization.onetimeproducts.

    Uses the library's own static-discovery loader, so the test also fails if
    the discovery document stops being packaged.

    Returns:
      set of str, dotted operation paths relative to the onetimeproducts
      resource, e.g. "batchUpdate", "purchaseOptions.offers.list".
    """
    document = json.loads(get_static_doc("androidpublisher", "v3"))
    resource = document["resources"]["monetization"]["resources"]["onetimeproducts"]

    def walk(node, prefix):
        found = set()
        for name in node.get("methods", {}):
            found.add("%s.%s" % (prefix, name) if prefix else name)
        for name, child in node.get("resources", {}).items():
            found |= walk(child, "%s.%s" % (prefix, name) if prefix else name)
        return found

    return walk(resource, "")


def _readme_table_rows():
    """Return the data rows of the README compatibility table.

    Returns:
      list of list of str, one list of cell values per data row.

    Raises:
      AssertionError: if a marker is missing or the table has no rows, so the
        test cannot pass on an empty table.
    """
    with open(README_PATH, encoding="utf-8") as f:
        readme = f.read()

    for marker in (TABLE_BEGIN, TABLE_END):
        assert marker in readme, "Marker %s is missing from README.md." % marker

    block = readme.split(TABLE_BEGIN, 1)[1].split(TABLE_END, 1)[0]

    rows = []
    for line in block.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        # Skip the header row and the |---|---| separator.
        if set("".join(cells)) <= set("-: "):
            continue
        if cells and cells[0].lower() == "operation":
            continue
        rows.append(cells)

    assert rows, "No table rows found between the markers in README.md."
    return rows


def _readme_operations():
    """Return the operation named in each README compatibility row."""
    operations = set()
    for cells in _readme_table_rows():
        match = re.search(r"`([A-Za-z0-9_.]+)`", cells[0])
        assert match, (
            "No operation name in README row %r. The first cell must hold the "
            "dotted name in backticks, e.g. `purchaseOptions.offers.list`." % (cells,)
        )
        name = match.group(1)
        # A set comparison would not catch a repeated row.
        assert name not in operations, (
            "Operation `%s` has more than one row in the README table." % name
        )
        operations.add(name)
    return operations


class TestDiscoveryDocumentSurface(unittest.TestCase):
    """The bundled discovery document exposes the expected operations."""

    def test_discovery_document_operation_set_is_unchanged(self):
        actual = _discovery_operations()

        added = sorted(actual - EXPECTED_OPERATIONS)
        removed = sorted(EXPECTED_OPERATIONS - actual)

        self.assertEqual(
            actual,
            set(EXPECTED_OPERATIONS),
            "The androidpublisher.v3 discovery document no longer matches "
            "EXPECTED_OPERATIONS.\n"
            "  Added: %s\n"
            "  Removed: %s\n"
            "Update EXPECTED_OPERATIONS and the README table together."
            % (added or "none", removed or "none"),
        )


class TestReadmeCompatibilityTable(unittest.TestCase):
    """README.md lists exactly the operations the client exposes."""

    def test_readme_documents_every_operation(self):
        documented = _readme_operations()

        missing = sorted(EXPECTED_OPERATIONS - documented)
        extra = sorted(documented - EXPECTED_OPERATIONS)

        self.assertEqual(
            documented,
            set(EXPECTED_OPERATIONS),
            "The README table disagrees with the discovery document.\n"
            "  Missing from README: %s\n"
            "  Not in the discovery document: %s"
            % (missing or "none", extra or "none"),
        )

    def test_readme_marks_only_supported_operations_as_supported(self):
        supported = set()
        for cells in _readme_table_rows():
            status = " ".join(cells[1:]).lower()
            if "not implemented" in status or "404" in status:
                continue
            match = re.search(r"`([A-Za-z0-9_.]+)`", cells[0])
            if match:
                supported.add(match.group(1))

        self.assertEqual(
            supported,
            set(SUPPORTED_OPERATIONS),
            "The README marks %s as supported; expected %s."
            % (sorted(supported), sorted(SUPPORTED_OPERATIONS)),
        )


if __name__ == "__main__":
    unittest.main()
