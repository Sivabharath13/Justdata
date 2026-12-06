@extends('layouts.app')

@section('title', $dataset->name)

@push('scripts')
    <script type="module" src="{{ asset('js/pages/dataset.js') }}"></script>
@endpush

@section('content')
    <nav class="breadcrumb"><a href="{{ route('dashboard') }}">Home</a><span>/</span><span>Datasets</span></nav>
    <header class="page-header">
        <div class="titles">
            <h1>{{ $dataset->name }}</h1>
            <div class="meta">
                <span class="status status-{{ $dataset->status }}">{{ $dataset->status }}</span>
                @if ($dataset->isReady())
                    <span class="chip"><x-icon name="layers" />{{ number_format($dataset->row_count) }} rows</span>
                    <span class="chip"><x-icon name="table" />{{ $dataset->col_count }} columns</span>
                    @if ($dataset->sheet_name)<span class="chip"><x-icon name="file" />Sheet {{ $dataset->sheet_name }}</span>@endif
                @endif
                <span class="chip"><x-icon name="clock" />Uploaded {{ $dataset->created_at->diffForHumans() }}</span>
            </div>
        </div>
    </header>

    @if (! $dataset->isReady())
        @php($failed = $dataset->status === 'failed')
        <section class="card progress-card" id="ingest-card" data-job-id="{{ $dataset->latestIngestJob?->id }}" data-status="{{ $dataset->status }}">
            <div id="ingest-running" @if ($failed) hidden @endif>
                <div class="progress-head">
                    <div class="spinner"></div>
                    <div>
                        <h2>Reading your file</h2>
                        <p class="muted small" id="job-step">Detecting the format, column types and data quality…</p>
                    </div>
                </div>
                <div class="bar"><span id="job-bar"></span></div>
            </div>
            <div id="ingest-failed" class="alert alert-danger" @unless ($failed) hidden @endunless role="alert">
                <x-icon name="alert" />
                <div>
                    <p><strong>We could not read this file.</strong></p>
                    <p class="alert-body" id="job-notice">{{ $dataset->error ?? 'Something went wrong while reading it.' }}</p>
                    <p class="alert-body small" style="margin-top:.4rem">Delete it below and upload it again, or try saving it as CSV (UTF-8).</p>
                </div>
            </div>
        </section>
    @else
        <form method="POST" action="{{ route('analyses.store', $dataset) }}" id="ask-form">
            @csrf
            <div class="card composer">
                <label for="question" class="sr-only">Your question</label>
                <textarea id="question" name="question" rows="3" maxlength="1000" required placeholder="Ask anything about this data, e.g. What drives revenue? Is satisfaction different by region?">{{ old('question') }}</textarea>
                <div class="composer-bar">
                    <span class="hint"><x-icon name="brain" style="width:14px;height:14px;vertical-align:-2px" /> {{ ($aiReady ?? false) ? 'The AI analyst picks and validates the method.' : 'Built-in rules pick the method. Connect an AI model in Settings for deeper answers.' }}</span>
                    <button type="submit" class="button"><x-icon name="sparkles" />Analyse</button>
                </div>
            </div>
            @error('question') <p class="field-error" style="margin-top:.5rem">{{ $message }}</p> @enderror
        </form>

        @php($numeric = $dataset->columns->first(fn ($c) => in_array($c->dtype, ['int', 'float'], true) && ! in_array($c->semantic_type, ['id', 'pii'], true)))
        @php($category = $dataset->columns->firstWhere('semantic_type', 'category'))
        @php($date = $dataset->columns->firstWhere('dtype', 'date'))
        @php($text = $dataset->columns->firstWhere('semantic_type', 'free_text'))
        @php($label = fn ($c) => str_replace('_', ' ', $c->name))
        <div class="suggestions" id="examples">
            <button type="button" class="suggestion"><x-icon name="sparkles" />Give me an overview of this data</button>
            @if ($numeric && $category)
                <button type="button" class="suggestion"><x-icon name="bars" />What is the total {{ $label($numeric) }} by {{ $label($category) }}?</button>
                <button type="button" class="suggestion"><x-icon name="chart" />Is {{ $label($numeric) }} different between {{ $label($category) }} groups?</button>
            @endif
            @if ($numeric)
                <button type="button" class="suggestion"><x-icon name="wand" />What drives {{ $label($numeric) }}?</button>
            @endif
            @if ($numeric && $date)
                <button type="button" class="suggestion"><x-icon name="chart" />Forecast {{ $label($numeric) }} for the next 6 months</button>
            @endif
            @if ($text)
                <button type="button" class="suggestion"><x-icon name="message" />What are the main themes in {{ $label($text) }}?</button>
            @endif
            <button type="button" class="suggestion"><x-icon name="layers" />Group the rows into segments</button>
        </div>

        <div class="tabs" role="tablist">
            <button type="button" class="tab active" data-tab="tab-overview" role="tab"><x-icon name="shield" />Overview</button>
            @php($pendingFixes = $recommendations->filter(fn ($rec) => $rec->status === \App\Enums\RecommendationStatus::Pending)->count())
            <button type="button" class="tab" data-tab="tab-quality" role="tab"><x-icon name="wand" />Fix suggestions <span class="count" id="quality-count">{{ $pendingFixes }}</span></button>
            <button type="button" class="tab" data-tab="tab-columns" role="tab"><x-icon name="table" />Columns <span class="count">{{ $dataset->columns->count() }}</span></button>
            @if (! empty($preview))
                <button type="button" class="tab" data-tab="tab-preview" role="tab"><x-icon name="layers" />Preview</button>
            @endif
            <button type="button" class="tab" data-tab="tab-history" role="tab"><x-icon name="message" />Questions <span class="count">{{ $analyses->count() }}</span></button>
        </div>

        <section id="tab-overview" class="tab-panel">
            @php($score = (int) $dataset->health_score)
            @php($tone = $score >= 80 ? '' : ($score >= 60 ? 'ok' : 'poor'))
            <div class="grid grid-main-side">
                <div class="card">
                    <div class="card-header"><h2>Data health</h2></div>
                    <div class="health">
                        <div class="gauge {{ $tone }}" style="--value: {{ $score }}"><div><div><strong>{{ $score }}</strong><span>of 100</span></div></div></div>
                        <div style="flex:1;min-width:0">
                            <p><strong>{{ $score >= 80 ? 'Good to analyse' : ($score >= 60 ? 'Usable, with some issues' : 'Needs attention') }}</strong></p>
                            <p class="muted small">Based on missing values, duplicates, mixed types and outliers. Cleaning for each analysis is automatic and logged.</p>
                            @if ($pendingFixes > 0)
                                <button type="button" class="button button-secondary button-sm" style="margin-top:.6rem" data-open-tab="tab-quality"><x-icon name="wand" />{{ $pendingFixes }} suggested {{ \Illuminate\Support\Str::plural('fix', $pendingFixes) }}</button>
                            @endif
                        </div>
                    </div>
                    @if (! empty($dataset->health_issues))
                        <h3 style="margin:1.25rem 0 .4rem">Top issues</h3>
                        <ul class="issue-list">
                            @foreach ($dataset->health_issues as $issue)
                                <li><x-icon name="alert" /><span>{{ $issue }}</span></li>
                            @endforeach
                        </ul>
                    @else
                        <p class="alert alert-success" style="margin:1rem 0 0"><x-icon name="check" />No major issues found.</p>
                    @endif
                </div>

                @php($groups = [
                    'Numbers' => ['n' => $dataset->columns->whereIn('dtype', ['int', 'float'])->count(), 'c' => 'var(--info)'],
                    'Categories' => ['n' => $dataset->columns->where('semantic_type', 'category')->count(), 'c' => 'var(--primary)'],
                    'Dates' => ['n' => $dataset->columns->where('dtype', 'date')->count(), 'c' => 'var(--warning)'],
                    'Free text' => ['n' => $dataset->columns->where('semantic_type', 'free_text')->count(), 'c' => 'var(--success)'],
                ])
                @php($other = max(0, $dataset->col_count - array_sum(array_column($groups, 'n'))))
                @php($groups['Other'] = ['n' => $other, 'c' => 'var(--border-strong)'])
                <div class="card">
                    <div class="card-header"><h2>What's inside</h2></div>
                    <div class="type-mix">
                        @foreach ($groups as $name => $group)
                            @if ($group['n'] > 0)<span style="width: {{ round(100 * $group['n'] / max(1, $dataset->col_count), 2) }}%; background: {{ $group['c'] }}" title="{{ $name }}"></span>@endif
                        @endforeach
                    </div>
                    <div class="legend">
                        @foreach ($groups as $name => $group)
                            @if ($group['n'] > 0)<span><i style="background: {{ $group['c'] }}"></i>{{ $name }} · {{ $group['n'] }}</span>@endif
                        @endforeach
                    </div>
                    @php($missing = $dataset->columns->where('missing_pct', '>', 0)->sortByDesc('missing_pct')->take(4))
                    @if ($missing->isNotEmpty())
                        <h3 style="margin:1.25rem 0 .5rem">Most missing</h3>
                        <ul class="plain-list small">
                            @foreach ($missing as $column)
                                <li class="row" style="gap:.6rem"><span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis">{{ $column->name }}</span><span class="muted">{{ rtrim(rtrim(number_format($column->missing_pct, 1), '0'), '.') }}%</span></li>
                            @endforeach
                        </ul>
                    @endif
                </div>
            </div>
        </section>

        @php($qualityJob = $dataset->latestQualityJob)
        @php($qualityActive = $qualityJob && in_array($qualityJob->status->value, ['queued', 'running'], true))
        <section id="tab-quality" class="tab-panel" hidden>
            <div class="card quality-intro">
                <div class="grow">
                    <p><strong>Suggested fixes</strong></p>
                    <p class="muted small">Approved fixes change the working copy used for your analyses. Your uploaded data is never changed, and you can undo a fix at any time.</p>
                    <p class="muted small" id="quality-progress" role="status" @unless ($qualityActive) hidden @endunless>Checking data quality…</p>
                </div>
                <button type="button" class="button button-secondary button-sm" id="quality-recheck"
                        data-url="{{ route('recommendations.recheck', $dataset) }}"
                        data-job-id="{{ $qualityActive ? $qualityJob->id : '' }}"
                        @if ($qualityActive) disabled @endif><x-icon name="shield" />{{ $recommendations->isEmpty() ? 'Check data quality' : 'Re-check' }}</button>
            </div>

            @if ($recommendations->isEmpty())
                <div class="card empty">
                    <span class="icon-wrap"><x-icon name="check" /></span>
                    <h3>No suggested fixes</h3>
                    <p>Nothing needs your attention, or this dataset has not been checked yet. Run a check to look for missing values, duplicates, mixed types and outliers.</p>
                </div>
            @else
                <div class="rec-list">
                    @foreach ($recommendations as $rec)
                        @php($evidence = $rec->evidence ?? [])
                        @php($pending = $rec->status === \App\Enums\RecommendationStatus::Pending)
                        @php($severity = ['high' => ['Fix first', 'badge-danger'], 'medium' => ['Worth fixing', 'badge-warning'], 'low' => ['Minor', '']][$rec->severity] ?? ['Minor', ''])
                        <article class="card rec" data-status="{{ $rec->status->value }}" data-url="{{ route('recommendations.update', [$dataset, $rec]) }}">
                            <div class="rec-head">
                                <span class="badge {{ $severity[1] }}">{{ $severity[0] }}</span>
                                <h3>{{ $rec->title }}</h3>
                                <span class="chip" title="Who wrote this explanation">{{ $rec->worded_by === 'ai' ? 'Written by AI' : 'Built-in rules' }}</span>
                            </div>
                            <p>{{ $rec->explanation }}</p>
                            @if ($rec->issue_type !== 'pii')
                                <p class="muted small rec-evidence">
                                    {{ ($evidence['estimated'] ?? false) ? 'About ' : '' }}{{ number_format((int) ($evidence['count'] ?? 0)) }} of {{ number_format((int) ($evidence['rows'] ?? 0)) }} rows · {{ rtrim(rtrim(number_format((float) ($evidence['pct'] ?? 0), 1), '0'), '.') }}%@if ($rec->column_name) · column {{ $rec->column_name }}@endif
                                </p>
                            @endif
                            <div class="rec-pending" @unless ($pending) hidden @endunless>
                                @if ($rec->isActionable())
                                    <fieldset class="rec-options">
                                        <legend class="sr-only">Choose a fix</legend>
                                        @foreach ($rec->options as $option)
                                            <label class="rec-option">
                                                <input type="radio" name="option-{{ $rec->id }}" value="{{ $option['key'] }}" @checked($option['key'] === $rec->suggested_option)>
                                                <span>{{ $option['label'] }}</span>
                                                @if ($option['key'] === $rec->suggested_option)<span class="badge badge-primary">Suggested</span>@endif
                                            </label>
                                        @endforeach
                                    </fieldset>
                                @endif
                                <div class="rec-actions">
                                    @if ($rec->isActionable())
                                        <button type="button" class="button button-sm" data-decision="apply"><x-icon name="check" />Apply fix</button>
                                    @endif
                                    <button type="button" class="button button-secondary button-sm" data-decision="dismiss"><x-icon name="x" />{{ $rec->isActionable() ? 'Dismiss' : 'Got it' }}</button>
                                </div>
                            </div>
                            <div class="rec-decided" @if ($pending) hidden @endif>
                                <span class="rec-outcome">{{ $rec->status === \App\Enums\RecommendationStatus::Applied ? 'Applied: '.$rec->chosenLabel() : 'Dismissed' }}</span>
                                <button type="button" class="button button-secondary button-sm" data-decision="reset"><x-icon name="arrow-left" />Undo</button>
                            </div>
                            <p class="field-error rec-error" role="alert" hidden></p>
                        </article>
                    @endforeach
                </div>
            @endif
        </section>

        <section id="tab-columns" class="tab-panel" hidden>
            <div class="table-wrap">
                <table class="data-table">
                    <thead><tr><th>Column</th><th>Type</th><th>Meaning</th><th class="num">Missing</th><th class="num">Unique</th><th>Summary</th><th>Issues</th></tr></thead>
                    <tbody>
                    @foreach ($dataset->columns as $column)
                        <tr>
                            <td><strong>{{ $column->name }}</strong>@if ($column->original_name !== $column->name)<br><span class="muted small">{{ $column->original_name }}</span>@endif</td>
                            <td><span class="type type-{{ $column->dtype }}">{{ $column->dtype }}</span></td>
                            <td>{{ $column->semantic_type ? str_replace('_', ' ', $column->semantic_type) : '–' }}</td>
                            <td class="num">
                                <div class="missing-bar">
                                    <span>{{ rtrim(rtrim(number_format($column->missing_pct, 1), '0'), '.') }}%</span>
                                    <div class="meter"><span style="width: {{ min(100, (float) $column->missing_pct) }}%"></span></div>
                                </div>
                            </td>
                            <td class="num">{{ number_format($column->n_unique) }}</td>
                            <td class="muted small">
                                @foreach (collect($column->stats ?? [])->only(['mean', 'median', 'min', 'max', 'top', 'first', 'last']) as $key => $value)
                                    {{ $key }} {{ is_float($value) ? round($value, 2) : \Illuminate\Support\Str::limit((string) $value, 24) }}@if (! $loop->last) · @endif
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
            <section id="tab-preview" class="tab-panel" hidden>
                <p class="muted small" style="margin-bottom:.6rem">First {{ count($preview) }} rows of the original upload. Approved fixes apply to the working copy used in analyses, not to this data.</p>
                <div class="table-wrap">
                    <table class="data-table compact">
                        <thead><tr>@foreach (array_keys($preview[0]) as $heading)<th>{{ $heading }}</th>@endforeach</tr></thead>
                        <tbody>
                        @foreach ($preview as $row)
                            <tr>@foreach ($row as $value)<td title="{{ \Illuminate\Support\Str::limit((string) $value, 300) }}">{{ \Illuminate\Support\Str::limit((string) $value, 60) }}</td>@endforeach</tr>
                        @endforeach
                        </tbody>
                    </table>
                </div>
            </section>
        @endif

        <section id="tab-history" class="tab-panel" hidden>
            @if ($analyses->isEmpty())
                <div class="card empty">
                    <span class="icon-wrap"><x-icon name="message" /></span>
                    <h3>No questions yet</h3>
                    <p>Ask one above, or pick a suggestion to start.</p>
                </div>
            @else
                <div class="card" style="padding: .4rem 1rem">
                    <ul class="list">
                        @foreach ($analyses as $analysis)
                            <li class="list-item">
                                <span class="lead-icon"><x-icon name="message" /></span>
                                <div class="grow">
                                    <a class="title" href="{{ route('analyses.show', $analysis) }}">{{ $analysis->question }}</a>
                                    <div class="sub">{{ $analysis->created_at->diffForHumans() }}</div>
                                </div>
                                <span class="status status-{{ $analysis->status->value }}">{{ str_replace('_', ' ', $analysis->status->value) }}</span>
                            </li>
                        @endforeach
                    </ul>
                </div>
            @endif
        </section>
    @endif

    <form method="POST" action="{{ route('datasets.destroy', $dataset) }}" class="danger-zone" id="delete-form">
        @csrf
        @method('DELETE')
        <p><strong>Delete this dataset</strong>Removes the file, its stored table and every analysis on it. This cannot be undone.</p>
        <button type="submit" class="button button-danger button-sm"><x-icon name="trash" />Delete</button>
    </form>
@endsection
