@extends('layouts.app')

@section('title', \Illuminate\Support\Str::limit($job->question, 60))

@push('scripts')
    <script src="{{ asset('vendor/echarts/echarts.min.js') }}"></script>
    <script type="module" src="{{ asset('js/pages/analysis.js') }}"></script>
@endpush

@section('content')
    <nav class="breadcrumb">
        <a href="{{ route('dashboard') }}">Home</a><span>/</span>
        @if ($job->dataset)
            <a href="{{ route('datasets.show', $job->dataset) }}">{{ $job->dataset->name }}</a><span>/</span>
        @endif
        <span>Analysis report</span>
    </nav>
    <header class="page-header">
        <div class="titles">
            <h1>{{ $job->question }}</h1>
            <div class="meta">
                <span class="chip"><x-icon name="clock" />{{ $job->created_at->format('j M Y, H:i') }}</span>
                @if ($job->dataset)<span class="chip"><x-icon name="database" />{{ $job->dataset->name }}</span>@endif
            </div>
        </div>
        <div class="report-actions no-print" id="report-actions" hidden>
            <button type="button" class="button button-secondary button-sm" id="copy-summary"><x-icon name="copy" />Copy summary</button>
            <button type="button" class="button button-secondary button-sm" id="print-report"><x-icon name="printer" />Print / PDF</button>
        </div>
    </header>

    <div id="analysis" data-job-id="{{ $job->id }}" data-result-url="{{ route('analyses.result', $job) }}">
        <section class="card progress-card" id="progress-card">
            <div class="progress-head">
                <div class="spinner"></div>
                <div>
                    <h2>Analysing your data</h2>
                    <p class="muted small" id="job-step">{{ $job->current_step ?? 'Waiting to start…' }}</p>
                </div>
            </div>
            <div class="bar"><span id="job-bar" style="width: {{ max(4, (int) $job->progress) }}%"></span></div>
            <ol class="steps" id="steps">
                <li data-at="0">Understand the question</li>
                <li data-at="15">Inspect the data profile</li>
                <li data-at="30">Choose and validate the method</li>
                <li data-at="45">Clean the data and compute</li>
                <li data-at="85">Check every number against the data</li>
                <li data-at="95">Write the report</li>
            </ol>
            <div class="alert alert-danger" id="job-failed" hidden role="alert" style="margin:1rem 0 0">
                <x-icon name="alert" /><div><p><strong>This analysis could not finish.</strong></p><p class="alert-body" id="job-notice"></p></div>
            </div>
        </section>

        <div id="result" hidden>
            <section class="report-hero">
                <div class="eyebrow"><x-icon name="sparkles" />The answer</div>
                <p class="answer" id="summary"></p>
                <div class="meta" id="hero-meta"></div>
            </section>

            <div id="findings-block">
                <div class="section-title">Key findings</div>
                <ol class="findings" id="findings"></ol>
            </div>

            <div id="kpis-block">
                <div class="section-title">Headline numbers</div>
                <div class="kpis" id="kpis"></div>
            </div>

            <div id="evidence-block">
                <div class="section-title">Evidence</div>
                <div class="charts" id="charts"></div>
                <div id="tables" style="margin-top:1rem"></div>
            </div>

            <div class="section-title">Method and confidence</div>
            <div class="grid grid-2">
                <div class="card">
                    <div class="card-header"><h2>Why this method</h2></div>
                    <dl class="definition" id="plan"></dl>
                </div>
                <div class="card">
                    <div class="card-header"><h2>Assumption checks</h2></div>
                    <ul class="checks" id="assumptions"></ul>
                </div>
            </div>

            <div class="card" id="caveats-card" hidden style="margin-top:1rem">
                <div class="card-header"><h2>Limitations and things to keep in mind</h2></div>
                <ul class="plain-list caveats" id="caveats"></ul>
            </div>

            <div class="section-title">How the data was prepared</div>
            <div class="card">
                <ol class="timeline" id="cleaning"></ol>
            </div>

            <details class="disclosure" id="code-block" style="margin-top:1rem" hidden>
                <summary><x-icon name="code" />Reproducible code and queries</summary>
                <div class="disclosure-body"><pre class="code" id="code"></pre></div>
            </details>

            @if ($job->dataset)
                <div class="section-title no-print">Ask next</div>
                <div class="followups no-print" id="followups"></div>
                <form method="POST" action="{{ route('analyses.store', $job->dataset) }}" id="ask-form" class="no-print" style="margin-top:1rem">
                    @csrf
                    <div class="card composer">
                        <label for="question" class="sr-only">Follow-up question</label>
                        <textarea id="question" name="question" rows="2" maxlength="1000" required placeholder="Ask a follow-up about {{ $job->dataset->name }}…"></textarea>
                        <div class="composer-bar">
                            <span class="hint">Opens a new report on the same dataset.</span>
                            <button type="submit" class="button"><x-icon name="sparkles" />Analyse</button>
                        </div>
                    </div>
                </form>
            @endif
        </div>
    </div>
@endsection
