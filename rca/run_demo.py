
"""Run the integrated OrderFlow Sentinel RCA demonstration.

Run from the project root:

    python -m rca.run_demo
    python -m rca.run_demo --url http://127.0.0.1:8000
"""

import argparse

from contracts.enums import IncidentStatus
from rca.integration import (
    BackendIntegrationError,
    diagnose_incident,
    fetch_incidents,
)


def main() -> None:
    """Fetch detected incidents, diagnose them, and submit results."""

    parser = argparse.ArgumentParser(
        description="OrderFlow Sentinel RCA integration demo"
    )
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:8000",
        help="Backend address",
    )
    args = parser.parse_args()

    print("\n" + "=" * 70)
    print("ORDERFLOW SENTINEL - ROOT CAUSE ANALYSIS")
    print("=" * 70)

    # Step 1: Retrieve incidents created by the Detection module.
    try:
        incidents = fetch_incidents(backend_url=args.url)
    except BackendIntegrationError as error:
        print(f"\nCould not retrieve incidents: {error}")
        return

    print(f"\nTotal incidents retrieved: {len(incidents)}")

    # Step 2: Select incidents that have not yet been diagnosed.
    pending_incidents = [
        incident
        for incident in incidents
        if incident.status == IncidentStatus.DETECTED
    ]

    print(f"Incidents awaiting diagnosis: {len(pending_incidents)}")

    if not pending_incidents:
        print("\nNo incidents require RCA processing.")
        return

    successful = 0
    failed = 0

    # Step 3: Diagnose and submit each incident.
    for index, incident in enumerate(pending_incidents, start=1):
        print("\n" + "-" * 70)
        print(f"INCIDENT {index}/{len(pending_incidents)}")
        print("-" * 70)

        print(f"Incident ID    : {incident.incident_id}")
        print(f"Order ID       : {incident.order_id}")
        print(f"Failure Type   : {incident.failure_type.value}")
        print(f"Failing Service: {incident.failing_service.value}")

        try:
            updated_incident = diagnose_incident(
                incident_id=incident.incident_id,
                backend_url=args.url,
            )

            print("\n--- RCA DIAGNOSIS ---")
            print(f"Root Cause         : {updated_incident.root_cause}")
            print(
                f"Confidence         : "
                f"{updated_incident.confidence:.2%}"
            )
            print(f"Risk Level         : {updated_incident.risk_level.value}")
            print(
                f"Recommended Action : "
                f"{updated_incident.recommended_action}"
            )

            print("\n--- BACKEND UPDATE ---")
            print(f"Incident ID : {updated_incident.incident_id}")
            print(f"New Status  : {updated_incident.status.value}")

            successful += 1

        except Exception as error:
            failed += 1
            print(f"\nDiagnosis failed: {error}")

    # Step 4: Display the final processing summary.
    print("\n" + "=" * 70)
    print("RCA PROCESSING SUMMARY")
    print("=" * 70)

    print(f"Total incidents retrieved : {len(incidents)}")
    print(f"Eligible for diagnosis    : {len(pending_incidents)}")
    print(f"Successfully diagnosed    : {successful}")
    print(f"Failed diagnoses          : {failed}")

    print("\nRCA demonstration completed.")
    print(f"Verify results at: {args.url}/docs")
    print("=" * 70)


if __name__ == "__main__":
    main()
