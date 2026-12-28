import argparse
import asyncio
import fcntl
import json
import math

import tinker
from dotenv import load_dotenv

from recovery import REPO, ROOT, SOURCE, analyze, now, original_run, validate_imports, write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--spend-cap-usd', type=float)
    parser.add_argument('--approval-note')
    parser.add_argument('--acknowledge-storage', action='store_true')
    args = parser.parse_args()
    if args.execute:
        if (not args.resume or args.spend_cap_usd is None or not math.isfinite(args.spend_cap_usd)
                or args.spend_cap_usd != 210.0 or not args.approval_note or not args.approval_note.strip()
                or not args.acknowledge_storage):
            raise SystemExit('Recovery execution requires --resume, the USD 210 aggregate cap, approval note, and storage acknowledgement')
    elif args.resume or args.spend_cap_usd is not None or args.approval_note or args.acknowledge_storage:
        raise SystemExit('Execution flags require --execute')
    with (SOURCE / '.run.lock').open('a+') as parent_lock, (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(parent_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest, protocol, preflight, requests, groups, rendered, ledger, saved, updates, pending = validate_imports()
        print(json.dumps({'mode': 'execute' if args.execute else 'preflight_only',
                          'frozen_files': len(manifest['files']), 'saved_model_responses': len(saved),
                          'completed_updates': len(updates), 'legacy_failure_hold_usd': ledger.legacy_hold,
                          'aggregate_accounted_usd': ledger.accounted(),
                          'aggregate_worst_case_accounted_usd': ledger.accounted() + pending}, indent=2), flush=True)
        if not args.execute:
            return
        load_dotenv(REPO / '.env')
        usage = tinker.AdminClient().get_current_checkpoint_storage_usage().result(timeout=60)
        rate = usage.effective_rate_usd_per_gigabyte_month
        if rate is None or not math.isfinite(rate) or rate <= 0:
            raise ValueError('Paid storage is not confirmed; no new sampling or training was started')
        write_json(ROOT / 'results/storage_confirmation.json', {
            'at': now(), 'effective_storage_rate_usd_per_billing_gb_month': rate,
            'account_checkpoint_count': sum(row.checkpoint_count for row in usage.data),
            'account_size_billing_gb': sum(row.size_gigabytes for row in usage.data),
            'note': 'Read-only confirmation of the user-enabled plan. Usage can lag. No account setting was changed.',
        })
        write_json(ROOT / 'results/recovery_authorization.json', {
            'at': now(), 'approval_note': args.approval_note, 'aggregate_token_cap_usd': 210,
            'storage_acknowledged': True,
        })
        asyncio.run(original_run.execute(args, protocol, requests, groups, rendered, preflight))
        analyze()


if __name__ == '__main__':
    main()
