<?php

declare(strict_types=1);

namespace App\Models;

use App\Enums\JobStatus;
use App\Enums\JobType;
use Database\Factories\AnalysisJobFactory;
use Illuminate\Database\Eloquent\Attributes\Hidden;
use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

/**
 * Rows are created only by JobService; the engine owns every column after insert (ADR 001 §5).
 */
#[Hidden(['payload', 'locked_by', 'locked_at', 'attempts'])]
class AnalysisJob extends Model
{
    /** @use HasFactory<AnalysisJobFactory> */
    use HasFactory;

    // Nothing is mass-assignable: JobService sets each insert column explicitly.
    protected $guarded = ['*'];

    protected function casts(): array
    {
        return [
            'type' => JobType::class,
            'status' => JobStatus::class,
            'payload' => 'array',
            'progress' => 'integer',
            'attempts' => 'integer',
            'locked_at' => 'datetime',
            'started_at' => 'datetime',
            'finished_at' => 'datetime',
        ];
    }

    /** @return BelongsTo<User, $this> */
    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }
}
