<?php

declare(strict_types=1);

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

// Written by the engine for one analysis job; read-only in PHP.
class Report extends Model
{
    protected $guarded = ['*'];

    protected function casts(): array
    {
        return [
            'body' => 'array',
            'caveats' => 'array',
            'follow_ups' => 'array',
            'grounding_passed' => 'boolean',
        ];
    }
}
