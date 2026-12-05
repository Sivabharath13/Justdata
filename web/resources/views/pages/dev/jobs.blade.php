@extends('layouts.app')

@section('title', 'Job queue demo')

@push('scripts')
    <script type="module" src="{{ asset('js/pages/dev-jobs.js') }}"></script>
@endpush

@section('content')
    <h1>Job queue demo <span class="badge">dev only</span></h1>
    <p class="muted">Starts a <code>noop</code> job. Run the worker with <code>cd engine &amp;&amp; .venv/bin/python -m app.worker</code>.</p>

    <section class="card">
        <form id="noop-form" action="{{ route('dev.jobs.store') }}" method="POST" class="form form-inline" novalidate>
            <label for="steps">Steps</label>
            <input id="steps" name="steps" type="number" min="1" max="20" value="5" required>

            <label for="step_ms">Milliseconds per step</label>
            <input id="step_ms" name="step_ms" type="number" min="0" max="5000" value="800" required>

            <label for="fail_at_step">Fail at step (optional)</label>
            <input id="fail_at_step" name="fail_at_step" type="number" min="1" max="20">

            <button type="submit" class="button">Start job</button>
        </form>

        <progress id="job-progress" class="job-progress" max="100" value="0"></progress>
        <p id="job-status" class="job-status" aria-live="polite"></p>
        <p id="job-step" class="muted"></p>
        <p id="job-notice" class="field-error" role="status"></p>
    </section>
@endsection
