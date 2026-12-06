<?php

declare(strict_types=1);

namespace App\Enums;

// Mirrors engine/app/jobs/types.py JobType.
enum JobType: string
{
    case Ingest = 'ingest';
    case Analyze = 'analyze';
    case Export = 'export';
    case Quality = 'quality'; // M24: re-check data quality recommendations
    case Noop = 'noop'; // local/testing only (ADR 001 §10)

    public function isAllowedIn(string $environment): bool
    {
        return $this !== self::Noop || in_array($environment, ['local', 'testing'], true);
    }
}
