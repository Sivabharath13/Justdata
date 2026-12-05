<?php

declare(strict_types=1);

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

// Written by the engine for one analysis job; read-only in PHP.
class AnalysisPlan extends Model
{
    protected $guarded = ['*'];

    protected function casts(): array
    {
        return [
            'params' => 'array',
            'steps' => 'array',
            'approved_at' => 'datetime',
        ];
    }
}
