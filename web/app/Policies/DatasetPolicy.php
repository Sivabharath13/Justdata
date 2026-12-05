<?php

declare(strict_types=1);

namespace App\Policies;

use App\Models\Dataset;
use App\Models\User;
use Illuminate\Auth\Access\Response;

class DatasetPolicy
{
    // 404 instead of 403 so dataset ids can't be probed for existence.
    public function view(User $user, Dataset $dataset): Response
    {
        return $dataset->user_id === $user->id ? Response::allow() : Response::denyAsNotFound();
    }

    public function delete(User $user, Dataset $dataset): Response
    {
        return $this->view($user, $dataset);
    }
}
