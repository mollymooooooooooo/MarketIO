import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { extractApiError } from "../api/client";
import { authApi } from "../api/endpoints";
import { useAuthStore } from "../store/authStore";
import { useToastStore } from "../store/toastStore";

export function AuthPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const setAuth = useAuthStore((s) => s.setAuth);
  const pushToast = useToastStore((s) => s.pushToast);

  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [firstName, setFirstName] = useState("");

  const authMutation = useMutation({
    mutationFn: () =>
      mode === "login"
        ? authApi.login({ email, password })
        : authApi.register({
            email,
            password,
            password_confirm: passwordConfirm,
            first_name: firstName,
          }),
    onSuccess: (data) => {
      setAuth(data.user, data.access, data.refresh);
      queryClient.invalidateQueries();
      pushToast({ title: mode === "login" ? "Вход выполнен" : "Аккаунт создан", variant: "success" });
      navigate("/");
    },
    onError: (err) => {
      pushToast({ title: "Ошибка авторизации", description: extractApiError(err), variant: "error" });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    authMutation.mutate();
  };

  return (
    <div className="mx-auto max-w-md rounded-2xl border border-zinc-200 bg-white p-6">
      <div className="mb-6 flex gap-2 rounded-xl bg-zinc-100 p-1 text-sm font-medium">
        <button
          type="button"
          onClick={() => setMode("login")}
          className={`flex-1 rounded-lg py-2 ${mode === "login" ? "bg-white shadow-sm" : "text-zinc-600"}`}
        >
          Вход
        </button>
        <button
          type="button"
          onClick={() => setMode("register")}
          className={`flex-1 rounded-lg py-2 ${mode === "register" ? "bg-white shadow-sm" : "text-zinc-600"}`}
        >
          Регистрация
        </button>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <input
          type="email"
          required
          placeholder="Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm"
        />
        {mode === "register" && (
          <input
            type="text"
            placeholder="Имя"
            value={firstName}
            onChange={(e) => setFirstName(e.target.value)}
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm"
          />
        )}
        <input
          type="password"
          required
          minLength={8}
          placeholder="Пароль (минимум 8 символов)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm"
        />
        {mode === "register" && (
          <input
            type="password"
            required
            minLength={8}
            placeholder="Повторите пароль"
            value={passwordConfirm}
            onChange={(e) => setPasswordConfirm(e.target.value)}
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm"
          />
        )}
        <button
          type="submit"
          disabled={authMutation.isPending}
          className="w-full rounded-xl bg-zinc-900 py-2.5 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50"
        >
          {mode === "login" ? "Войти" : "Зарегистрироваться"}
        </button>
      </form>
    </div>
  );
}