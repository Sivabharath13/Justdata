<?php

declare(strict_types=1);

namespace App\Enums;

// Mirrors engine/app/jobs/types.py JobStatus.
enum JobStatus: string
{
    case Queued = 'queued';
    case Running = 'running';
    case AwaitingApproval = 'awaiting_approval';
    case Done = 'done';
    case Failed = 'failed';
    case Cancelled = 'cancelled';

    public function isTerminal(): bool
    {
        return in_array($this, [self::Done, self::Failed, self::Cancelled], true);
    }

    /** @return list<self> */
    public static function cancellable(): array
    {
        return [self::Queued, self::AwaitingApproval, self::Running];
    }
}
