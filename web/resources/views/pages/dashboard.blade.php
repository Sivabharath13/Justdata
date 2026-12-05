@extends('layouts.app')

@section('title', 'Dashboard')

@section('content')
    <h1>Hello, {{ $user->name }}</h1>

    <section class="card empty-state">
        <h2>No datasets yet</h2>
        <p class="muted">Soon you'll upload a CSV or Excel file here and ask it questions in plain words.</p>
    </section>
@endsection
