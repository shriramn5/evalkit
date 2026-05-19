export default function Pagination({ pagination, onChange }) {
  const { page, total_pages, total_count } = pagination;
  return (
    <div className="pagination">
      <span>
        {total_count} messages · page {page} of {total_pages}
      </span>
      <button disabled={page <= 1} onClick={() => onChange(page - 1)}>
        ‹ Prev
      </button>
      <button disabled={page >= total_pages} onClick={() => onChange(page + 1)}>
        Next ›
      </button>
    </div>
  );
}
