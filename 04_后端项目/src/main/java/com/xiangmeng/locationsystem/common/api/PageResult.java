package com.xiangmeng.locationsystem.common.api;

/**
 * 分页信息。
 *
 * <p>字段与开发规范 4.2 节的 {@code pagination} 结构一致（page / size / total）。
 *
 * @author A2 Backend
 */
public class PageResult {

    /** 当前页码，从 1 开始。 */
    private int page;

    /** 每页条数。 */
    private int size;

    /** 总记录数。 */
    private long total;

    /** 总页数。 */
    private int totalPages;

    public PageResult() {
        // 供 Jackson 反序列化使用
    }

    /**
     * 构造分页信息。
     *
     * @param page  当前页码
     * @param size  每页条数
     * @param total 总记录数
     */
    public PageResult(int page, int size, long total) {
        this.page = page;
        this.size = size;
        this.total = total;
        this.totalPages = size <= 0 ? 0 : (int) Math.ceil((double) total / size);
    }

    public int getPage() {
        return page;
    }

    public void setPage(int page) {
        this.page = page;
    }

    public int getSize() {
        return size;
    }

    public void setSize(int size) {
        this.size = size;
    }

    public long getTotal() {
        return total;
    }

    public void setTotal(long total) {
        this.total = total;
    }

    public int getTotalPages() {
        return totalPages;
    }

    public void setTotalPages(int totalPages) {
        this.totalPages = totalPages;
    }
}
