@extends('layouts.app')

@section('title', 'Create account')

@section('content')
    <section class="card auth-card">
        <h1>Create your account</h1>

        <form method="POST" action="{{ route('register') }}" class="form" novalidate>
            @csrf

            <label for="name">Name</label>
            <input id="name" name="name" type="text" value="{{ old('name') }}" required autofocus maxlength="120" autocomplete="name">
            @error('name') <p class="field-error">{{ $message }}</p> @enderror

            <label for="email">Email</label>
            <input id="email" name="email" type="email" value="{{ old('email') }}" required maxlength="190" autocomplete="username">
            @error('email') <p class="field-error">{{ $message }}</p> @enderror

            <label for="password">Password</label>
            <input id="password" name="password" type="password" required autocomplete="new-password">
            <p class="hint">At least 12 characters, with upper and lower case letters and a number.</p>
            @error('password') <p class="field-error">{{ $message }}</p> @enderror

            <label for="password_confirmation">Confirm password</label>
            <input id="password_confirmation" name="password_confirmation" type="password" required autocomplete="new-password">

            <button type="submit" class="button">Create account</button>
        </form>

        <p class="muted">Already registered? <a href="{{ route('login') }}">Log in</a></p>
    </section>
@endsection
