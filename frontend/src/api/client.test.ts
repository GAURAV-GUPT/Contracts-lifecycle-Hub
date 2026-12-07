import { describe, expect, it, vi } from "vitest";
import { ApiError, createApi, memoryTokenStore } from "./client";

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function setup(responses: Response[]) {
  const fetchFn = vi.fn<typeof fetch>();
  responses.forEach((r) => fetchFn.mockResolvedValueOnce(r));
  const tokens = memoryTokenStore();
  const onUnauthorized = vi.fn();
  const api = createApi({ baseUrl: "http://api.test", fetchFn, tokens, onUnauthorized });
  return { api, fetchFn, tokens, onUnauthorized };
}

describe("api client", () => {
  it("logs in with a form-encoded body and stores the token", async () => {
    const { api, fetchFn, tokens } = setup([jsonResponse({ access_token: "tok", token_type: "bearer" })]);
    await api.login("legal@example.com", "pw");

    const [url, init] = fetchFn.mock.calls[0];
    expect(url).toBe("http://api.test/api/auth/token");
    expect(init?.method).toBe("POST");
    expect(String(init?.body)).toBe("username=legal%40example.com&password=pw");
    expect(tokens.get()).toBe("tok");
  });

  it("sends the bearer token on authenticated calls", async () => {
    const { api, fetchFn, tokens } = setup([jsonResponse({ id: 1, email: "a@b.c", full_name: "A", role: "legal" })]);
    tokens.set("tok");
    await api.me();
    const headers = new Headers(fetchFn.mock.calls[0][1]?.headers);
    expect(headers.get("Authorization")).toBe("Bearer tok");
  });

  it("throws ApiError with the server's detail message", async () => {
    const { api } = setup([jsonResponse({ detail: "Only draft contracts can be edited" }, 409)]);
    const err = await api.updateContract(1, { title: "x" }).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(409);
    expect(err.message).toBe("Only draft contracts can be edited");
  });

  it("formats FastAPI validation errors readably", async () => {
    const { api } = setup([
      jsonResponse({ detail: [{ loc: ["body", "end_date"], msg: "Value error, end_date must be on or after start_date" }] }, 422),
    ]);
    const err = await api.createContract({ title: "x", contract_type: "nda" }).catch((e) => e);
    expect(err.message).toContain("end_date must be on or after start_date");
  });

  it("clears the token and notifies on 401", async () => {
    const { api, tokens, onUnauthorized } = setup([jsonResponse({ detail: "Not authenticated" }, 401)]);
    tokens.set("expired");
    await expect(api.me()).rejects.toBeInstanceOf(ApiError);
    expect(tokens.get()).toBeNull();
    expect(onUnauthorized).toHaveBeenCalledOnce();
  });

  it("builds list filters into the query string, skipping empty values", async () => {
    const { api, fetchFn } = setup([jsonResponse([])]);
    await api.listContracts({ status: "active", contract_type: undefined, q: "" });
    expect(fetchFn.mock.calls[0][0]).toBe("http://api.test/api/contracts?status=active");
  });

  it("uploads documents as multipart without forcing a content-type", async () => {
    const { api, fetchFn } = setup([jsonResponse({ id: 9, version_no: 1 }, 201)]);
    const file = new File(["%PDF"], "c.pdf", { type: "application/pdf" });
    await api.uploadVersion(5, file);
    const [url, init] = fetchFn.mock.calls[0];
    expect(url).toBe("http://api.test/api/contracts/5/versions");
    expect(init?.body).toBeInstanceOf(FormData);
    expect(new Headers(init?.headers).has("Content-Type")).toBe(false);
  });
});
