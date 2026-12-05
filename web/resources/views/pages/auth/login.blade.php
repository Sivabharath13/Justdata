@extends('layouts.app')

@section('title', 'Log in')

@section('content')
    <section class="card auth-card">
        <h1>Log in</h1>
        <p class="muted">Ask your data a question.</p>

        <form method="POST" action="{{ route('login') }}" class="form" novalidate>
            @csrf

            <label for="email">Email</label>
            <input id="email" name="email" type="email" value="{{ old('email') }}" required autofocus autocomplete="username">
            @error('email') <p class="field-error">{{ $message }}</p> @enderror

            <label for="password">Password</label>
            <input id="password" name="password" type="password" required autocomplete="current-password">
            @error('password') <p class="field-error">{{ $message }}</p> @enderror

            <button type="submit" class="button">Log in</button>
        </form>

        <p class="muted">No account yet? <a href="{{ route('register') }}">Create one</a></p>
    </section>
@endsection
