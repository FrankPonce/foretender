"""TED v3 search fields we pull. Grouped by what the precursor rules need."""

IDENT = ["publication-number", "notice-type", "form-type", "notice-subtype", "publication-date",
         "dispatch-date", "procedure-identifier", "procedure-type", "notice-version", "legal-basis"]
BUYER = ["organisation-name-buyer", "organisation-identifier-buyer", "buyer-country", "buyer-city",
         "buyer-legal-type", "main-activity", "place-of-performance-country-proc",
         "place-of-performance-subdiv-proc", "place-of-performance-subdiv-lot"]
WHAT = ["title-proc", "title-lot", "description-proc", "classification-cpv", "main-classification-proc",
        "main-classification-lot", "identifier-lot"]
VALUE = ["estimated-value-proc", "estimated-value-cur-proc", "estimated-value-lot", "total-value",
         "total-value-cur", "result-value-lot", "framework-maximum-value-lot", "BT-709-LotResult"]
TIME = ["BT-36-Lot", "BT-536-Lot", "BT-537-Lot", "BT-58-Lot", "BT-57-Lot", "option-description-lot",
        "recurrence-lot", "recurrence-description-lot", "future-notice", "deadline-receipt-tender-date-lot"]
SHAPE = ["framework-agreement-lot", "dps-usage-lot", "eu-funds-programme-lot", "eu-funds-details-lot",
         "BT-765-Lot", "BT-766-Lot"]
RESULT = ["BT-759-LotResult", "received-submissions-type-code", "received-submissions-type-val",
          "BT-142-LotResult", "BT-13713-LotResult", "winner-name", "winner-identifier", "winner-country",
          "winner-size", "winner-decision-date", "contract-conclusion-date", "tender-lot-identifier"]
LINK = ["previous-planning-identifier-lot", "previous-notice-id-proc", "modification-previous-notice-identifier",
        "change-notice-version-identifier", "BT-1252-Procedure", "direct-award-justification-previous-procedure-identifier-proct",
        "framework-notice-id", "modification-description", "modification-reason-description",
        "direct-award-justification-proc"]

FIELDS = IDENT + BUYER + WHAT + VALUE + TIME + SHAPE + RESULT + LINK
