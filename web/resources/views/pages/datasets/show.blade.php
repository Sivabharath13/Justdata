@extends('layouts.app')

@section('title', $dataset->name)

@push('scripts')
    <script type="module" src="{{ asset('js/pages/dataset.js') }}"></script>
@endpush

@section('content')
    <p><a href="{{ route('dashboard') }}">← Dashboard</a></p>
    <h1>{{ $dataset->name }}</h1>

    @if (! $dataset->isReady())
        <section class="card" id="ingest-card" data-job-id="{{ $dataset->latestIngestJob?->id }}" data-status="{{ $dataset->status }}">
            <h2>Reading your file…</h2>
            <progress id="job-progress" class="job-progress" max="100" value="0"></progress>
            <p id="job-step" class="muted"></p>
            <p id="job-notice" class="field-error" role="status">{{ $dataset->status === 'failed' ? ($dataset->error ?? 'We could not read this file.') : '' }}</p>
        </section>
    @else
        <div class="grid-2">
            <section class="card health-card">
                <h2>Data health</h2>
                <p class="health-score health-{{ $dataset->health_score >= 80 ? 'good' : ($dataset->health_score >= 60 ? 'ok' : 'poor') }}">
                    {{ $dataset->health_score }}<span>/100</span>
                </p>
                <p class="muted">{{ number_format($dataset->row_count) }} rows · {{ $dataset->col_count }} columns{{ $dataset->sheet_name ? ' · sheet '.$dataset->sheet_name : '' }}</p>
                @if (! empty($dataset->health_issues))
                    <h3>Top issues</h3>
                    <ul class="plain-list issues">
                        @foreach ($dataset->health_issues as $issue)
                            <li>{{ $issue }}</li>
                        @endforeach
                    </ul>
                @else
                    <p>No major issues found.</p>
                @endif
            </section>

            <section class="card">
                <h2>Ask a question</h2>
                <form method="POST" action="{{ route('analyses.store', $dataset) }}" class="form">
                    @csrf
                    <label for="question">What do you want to know?</label>
                    <textarea id="question" name="question" rows="3" maxlength="1000" required placeholder="e.g. What are total sales by region?">{{ old('question') }}</textarea>
                    @error('question') <p class="field-error">{{ $message }}</p> @enderror
                    <button type="submit" class="button">Analyse</button>
                </form>
                <p class="muted">Try:</p>
                <ul class="plain-list examples" id="examples">
                    <li><button type="button" class="link-button">Give me an overview of this data</button></li>
                    @php($numeric = $dataset->columns->firstWhere(fn ($c) => in_array($c->dtype, ['int', 'float'], true) && $c->semantic_type !== 'id'))
                    @php($category = $dataset->columns->firstWhere('semantic_type', 'category'))
                    @php($date = $dataset->columns->firstWhere('dtype', 'date'))
                    @php($text = $dataset->columns->firstWhere('semantic_type', 'free_text'))
                    @if ($numeric && $category)
                        <li><button type="button" class="link-button">What is the total {{ $numeric->name }} by {{ $category->name }}?</button></li>
                        <li><button type="button" class="link-button">Is {{ $numeric->name }} different between {{ $category->name }} groups?</button></li>
                    @endif
                    @if ($numeric)
                        <li><button type="button" class="link-button">What drives {{ $numeric->name }}?</button></li>
                    @endif
                    @if ($numeric && $date)
                        <li><button type="button" class="link-button">Forecast {{ $numeric->name }} for the next 6 months</button></li>
                    @endif
                    @if ($text)
                        <li><button type="button" class="link-button">What are the main themes in {{ $text->name }}?</button></li>
                    @endif
                    <li><button type="button" class="link-button">Group the rows into segments</button></li>
                </ul>
            </section>
        </div>

        <section class="card">
            <h2>Columns</h2>
            <div class="table-wrap">
                <table class="data-table">
                    <thead><tr><th>#</th><th>Column</th><th>Type</th><th>Meaning</th><th class="num">Missing</th><th class="num">Unique</th><th>Summary</th><th>Issues</th></tr></thead>
                    <tbody>
                    @foreach ($dataset->columns as $column)
                        <tr>
                            <td>{{ $column->position + 1 }}</td>
                            <td><strong>{{ $column->name }}</strong>@if ($column->original_name !== $column->name)<br><span class="muted">{{ $column->original_name }}</span>@endif</td>
                            <td>{{ $column->dtype }}</td>
                            <td>{{ $column->semantic_type ?? '–' }}</td>
                            <td class="num">{{ rtrim(rtrim(number_format($column->missing_pct, 1), '0'), '.') }}%</td>
                            <td class="num">{{ number_format($column->n_unique) }}</td>
                            <td class="muted small">
                                @foreach (collect($column->stats ?? [])->only(['mean', 'median', 'min', 'max', 'top', 'first', 'last']) as $key => $value)
                                    {{ $key }}: {{ is_float($value) ? round($value, 2) : \Illuminate\Support\Str::limit((string) $value, 24) }}@if (! $loop->last), @endif
                                @endforeach
                            </td>
                            <td class="small">{{ implode('; ', $column->issues ?? []) }}</td>
                        </tr>
                    @endforeach
                    </tbody>
                </table>
            </div>
        </section>

        @if (! empty($preview))
            <section class="card">
                <h2>Preview <span class="muted small">(first {{ count($preview) }} rows)</span></h2>
                <div class="table-wrap">
                    <table class="data-table compact">
                        <thead><tr>@foreach (array_keys($preview[0]) as $heading)<th>{{ $heading }}</th>@endforeach</tr></thead>
                        <tbody>
                        @foreach ($preview as $row)
                            <tr>@foreach ($row as $value)<td>{{ \Illuminate\Support\Str::limit((string) $value, 60) }}</td>@endforeach</tr>
                        @endforeach
                        </tbody>
                    </table>
                </div>
            </section>
        @endif

        @if ($analyses->isNotEmpty())
            <section class="card">
                <h2>Questions on this dataset</h2>
                <ul class="plain-list">
                    @foreach ($analyses as $analysis)
                        <li><a href="{{ route('analyses.show', $analysis) }}">{{ \Illuminate\Support\Str::limit($analysis->question, 120) }}</a> <span class="status status-{{ $analysis->status->value }}">{{ $analysis->status->value }}</span></li>
                    @endforeach
                </ul>
            </section>
        @endif
    @endif

    <form method="POST" action="{{ route('datasets.destroy', $dataset) }}" class="danger-zone" id="delete-form">
        @csrf
        @method('DELETE')
        <button type="submit" class="button button-quiet">Delete dataset</button>
    </form>
@endsection
