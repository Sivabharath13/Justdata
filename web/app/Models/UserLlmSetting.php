<?php

declare(strict_types=1);

namespace App\Models;

use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

class UserLlmSetting extends Model
{
    protected $fillable = ['enabled', 'provider', 'model', 'base_url'];

    /** The encrypted key never leaves the server in JSON or arrays. */
    protected $hidden = ['api_key_encrypted'];

    /** @return array<string, string> */
    protected function casts(): array
    {
        return ['enabled' => 'boolean'];
    }

    /** @return BelongsTo<User, $this> */
    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    public function hasKey(): bool
    {
        return $this->api_key_encrypted !== null;
    }
}
