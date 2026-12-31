/** What a tab's Page and Network events have told so far: whether it loaded, and which of its files failed. */
export class PageEvents {
  #isLoaded = false;
  #requests = new Map();
  #failed = [];

  /** Whether `load` has fired. */
  get isLoaded() {
    return this.#isLoaded;
  }

  /** The files that answered 404 or could not be fetched, in the order they did; a cancelled one is not a failure. */
  get failed() {
    return this.#failed;
  }

  /** Takes in one event, by its `method` and `parameters`. */
  record(method, parameters) {
    if (method === "Page.loadEventFired") this.#isLoaded = true;
    else if (method === "Network.requestWillBeSent") this.#noteRequest(parameters);
    else if (method === "Network.responseReceived") this.#noteResponse(parameters);
    else if (method === "Network.loadingFailed" && !parameters.canceled) this.#noteFailure(parameters);
  }

  #noteRequest({ requestId, frameId, request, type }) {
    this.#requests.set(requestId, { frameId, url: request.url, type });
  }

  #noteResponse({ frameId, response, type }) {
    if (response.status === 404) this.#failed.push({ frameId, url: response.url, type, what: 404 });
  }

  #noteFailure({ requestId, errorText }) {
    this.#failed.push({ ...this.#requests.get(requestId), what: errorText });
  }
}
