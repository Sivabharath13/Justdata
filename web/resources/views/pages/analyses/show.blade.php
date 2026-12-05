@extends('layouts.app')

@section('title', 'Analysis')

@push('scripts')
    <script src="{{ asset('vendor/echarts/echarts.min.js') }}"></script>
    <script type="module" src="{{ asset('js/pages/analysis.js') }}"></script>
@endpush

@section('content')
    <p>
        @if ($job->dataset)
            <a href="{{ route('datasets.show', $job->dataset) }}">← {{ $job->dataset->name }}</a>
        @else
            <a href="{{ route('dashboard') }}">← Dashboard</a>
        @endif
    </p>
    <h1 class="question">{{ $job->question }}</h1>

    <div id="analysis" data-job-id="{{ $job->id }}" data-result-url="{{ route('analyses.result', $job) }}">
        <section class="card" id="progress-card">
            <progress id="job-progress" class="job-progress" max="100" value="{{ $job->progress }}"></progress>
            <p id="job-step" class="muted">{{ $job->current_step ?? 'Waiting to start…' }}</p>
            <p id="job-notice" class="field-error" role="status"></p>
        </section>

        <div id="result" hidden>
            <section class="card summary-card">
                <h2>Answer</h2>
                <p id="summary" class="summary"></p>
                <ul id="findings" class="findings"></ul>
                <div id="kpis" class="kpis"></div>
            </section>

            <div class="tabs" role="tablist">
                <button type="button" class="tab active" data-tab="tab-results" role="tab">Results</button>
                <button type="button" class="tab" data-tab="tab-method" role="tab">How we did it</button>
            </div>

            <section id="tab-results" class="tab-panel">
                <div id="charts" class="charts"></div>
                <div id="tables"></div>
                <div class="card" id="caveats-card" hidden>
                    <h2>Things to keep in mind</h2>
                    <ul id="caveats" class="plain-list"></ul>
                </div>
                <div class="card" id="followups-card" hidden>
                    <h2>Ask next</h2>
                    <ul id="followups" class="plain-list"></ul>
                </div>
            </section>

            <section id="tab-method" class="tab-panel" hidden>
                <div class="card">
                    <h2>Method</h2>
                    <dl id="plan" class="plan"></dl>
                </div>
                <div class="card">
                    <h2>Checks</h2>
                    <ul id="assumptions" class="plain-list"></ul>
                </div>
                <div class="card">
                    <h2>Data cleaning log</h2>
                    <ol id="cleaning" class="cleaning"></ol>
                </div>
                <div class="card">
                    <h2>Code</h2>
                    <pre id="code" class="code"></pre>
                </div>
            </section>
        </div>
    </div>
@endsection
