"""Mock delivery modelled on Delhivery (PRD 11.6). Owner: Person 3.
GET /mock/delhivery/pincode/{pin} -> {pincode, serviceable}
POST /mock/delhivery/shipments -> {waybill: "DL<n>", status: "ASSIGNED" | "UNASSIGNED" (MOCK_NO_RIDER=true)}
"""

SERVICEABLE_PINCODES = {"632014", "632006", "600001"}
