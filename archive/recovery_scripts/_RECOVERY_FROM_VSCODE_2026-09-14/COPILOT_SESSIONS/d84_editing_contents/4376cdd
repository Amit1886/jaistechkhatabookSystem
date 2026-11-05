{% extends "base.html" %}

{% block content %}
<main class="container py-4" aria-labelledby="web-intelligence-title">
  <div class="mb-4">
    <span class="text-muted small text-uppercase">Web Research</span>
    <h1 id="web-intelligence-title" class="h3 mb-1">Public web intelligence</h1>
    <p class="text-muted mb-0">Research companies, products, suppliers, and market signals when public context matters.</p>
  </div>
  <section class="card shadow-sm border-0 mb-4" aria-labelledby="search-heading">
    <div class="card-body">
      <h2 id="search-heading" class="h5">Research a business question</h2>
      <form id="web-research-form" class="row g-3">
        {% csrf_token %}
        <div class="col-12">
          <label class="form-label" for="research-objective">Question or objective</label>
          <textarea id="research-objective" class="form-control" rows="3" maxlength="500" required placeholder="Find current public information about ABC Garments and its competitors"></textarea>
        </div>
        <div class="col-auto"><button class="btn btn-primary" type="submit" id="research-submit">Research on Web</button></div>
      </form>
      <div id="research-status" class="mt-3" role="status" aria-live="polite"></div>
    </div>
  </section>
  <section id="research-results" class="row g-3" aria-live="polite"></section>
</main>
<script>
(() => {
  const form = document.getElementById('web-research-form');
  const status = document.getElementById('research-status');
  const results = document.getElementById('research-results');
  const submit = document.getElementById('research-submit');
  const csrf = document.querySelector('[name=csrfmiddlewaretoken]').value;
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    submit.disabled = true;
    status.textContent = 'Researching...';
    results.replaceChildren();
    try {
      const response = await fetch('/api/v1/web-intelligence/search/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf},
        credentials: 'same-origin',
        body: JSON.stringify({objective: document.getElementById('research-objective').value})
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Web research is temporarily unavailable.');
      status.textContent = data.result_count ? `${data.result_count} sources found.` : 'No useful public information found.';
      (data.sources || []).forEach((source) => {
        const article = document.createElement('article');
        article.className = 'col-12 col-lg-6';
        article.innerHTML = '<div class="card h-100 border-0 shadow-sm"><div class="card-body"><span class="badge text-bg-light mb-2">Web Research</span><h3 class="h6"><a target="_blank" rel="noreferrer"></a></h3><p class="small text-muted mb-0"></p></div></div>';
        const link = article.querySelector('a');
        link.href = source.url;
        link.textContent = source.title;
        const excerpts = Array.isArray(source.excerpts) ? source.excerpts.join(' ') : source.excerpts;
        article.querySelector('p').textContent = excerpts || 'Source found; no excerpt was returned.';
        results.appendChild(article);
      });
    } catch (error) {
      status.textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  });
})();
</script>
{% endblock %}