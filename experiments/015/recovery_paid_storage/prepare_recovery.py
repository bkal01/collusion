import argparse
import json

from recovery import ROOT, prepare, validate_imports


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.verify_only:
        manifest, _, _, requests, _, _, ledger, saved, updates, pending = validate_imports()
        result = {'status': 'verified', 'frozen_files': len(manifest['files']),
                  'logical_cases': len(requests), 'saved_model_responses': len(saved),
                  'completed_updates': len(updates), 'accounted_usd': ledger.accounted(),
                  'pending_reservation_usd': pending,
                  'aggregate_worst_case_accounted_usd': ledger.accounted() + pending}
    else:
        result = prepare()
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
