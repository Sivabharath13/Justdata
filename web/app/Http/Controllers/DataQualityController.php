<?php

declare(strict_types=1);

namespace App\Http\Controllers;

use App\Http\Requests\DecideRecommendationRequest;
use App\Http\Resources\DataQualityRecommendationResource;
use App\Models\DataQualityRecommendation;
use App\Models\Dataset;
use App\Services\DataQualityService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\AnonymousResourceCollection;
use Illuminate\Support\Facades\Gate;

class DataQualityController extends Controller
{
    public function __construct(private readonly DataQualityService $quality) {}

    public function index(Dataset $dataset): AnonymousResourceCollection
    {
        Gate::authorize('view', $dataset);

        return DataQualityRecommendationResource::collection($dataset->recommendations()->orderBy('id')->get());
    }

    // The route uses scopeBindings(), so a recommendation of another dataset is a 404.
    public function update(DecideRecommendationRequest $request, Dataset $dataset, DataQualityRecommendation $recommendation): JsonResponse
    {
        $decided = $this->quality->decide(
            $recommendation, $request->user(), $request->string('decision')->toString(), $request->input('option'),
        );
        if (! $decided) {
            return response()->json(['message' => 'This suggestion was already updated. Refresh the page.'], 409);
        }

        return (new DataQualityRecommendationResource($recommendation))->response();
    }

    public function recheck(Request $request, Dataset $dataset): JsonResponse
    {
        Gate::authorize('view', $dataset);
        if (! $dataset->isReady()) {
            return response()->json(['message' => 'This dataset is not ready yet.'], 422);
        }
        $job = $this->quality->recheck($request->user(), $dataset);

        return response()->json(['job_id' => $job->id], 202);
    }
}
