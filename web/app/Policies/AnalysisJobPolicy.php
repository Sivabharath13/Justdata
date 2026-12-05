<?php

declare(strict_types=1);

namespace App\Policies;

use App\Models\AnalysisJob;
use App\Models\User;
use Illuminate\Auth\Access\Response;

class AnalysisJobPolicy
{
    // 404 instead of 403 so job ids can't be probed for existence.
    public function view(User $user, AnalysisJob $job): Response
    {
        return $job->user_id === $user->id ? Response::allow() : Response::denyAsNotFound();
    }
}
