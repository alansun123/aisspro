package com.xiangmeng.locationsystem.location.mapper;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.xiangmeng.locationsystem.location.dto.DimensionScore;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.List;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedTypes;

/**
 * PostgreSQL {@code jsonb} 类型处理器。
 *
 * <p>写入时以 {@link Types#OTHER} 传参，由 PostgreSQL 把未类型化文本隐式转换为 jsonb，
 * 避免 varchar → jsonb 的显式 CAST；读取时按字符串取回并反序列化为维度列表。
 *
 * @author A2 Backend
 */
@MappedTypes(List.class)
public class JsonbTypeHandler extends BaseTypeHandler<List<DimensionScore>> {

    /** 维度列表的类型引用。 */
    private static final TypeReference<List<DimensionScore>> TYPE_REFERENCE = new TypeReference<>() {
    };

    /** JSON 序列化器。 */
    private static final ObjectMapper OBJECT_MAPPER = new ObjectMapper();

    @Override
    public void setParameter(PreparedStatement ps, int i, List<DimensionScore> parameter,
                             JdbcType jdbcType) throws SQLException {
        if (parameter == null) {
            ps.setNull(i, Types.OTHER);
            return;
        }
        setNonNullParameter(ps, i, parameter, jdbcType);
    }

    @Override
    public void setNonNullParameter(PreparedStatement ps, int i, List<DimensionScore> parameter,
                                    JdbcType jdbcType) throws SQLException {
        try {
            ps.setObject(i, OBJECT_MAPPER.writeValueAsString(parameter), Types.OTHER);
        } catch (Exception ex) {
            throw new SQLException("维度 JSONB 序列化失败", ex);
        }
    }

    @Override
    public List<DimensionScore> getNullableResult(ResultSet rs, String columnName) throws SQLException {
        return parse(rs.getString(columnName));
    }

    @Override
    public List<DimensionScore> getNullableResult(ResultSet rs, int columnIndex) throws SQLException {
        return parse(rs.getString(columnIndex));
    }

    @Override
    public List<DimensionScore> getNullableResult(CallableStatement cs, int columnIndex) throws SQLException {
        return parse(cs.getString(columnIndex));
    }

    /**
     * 解析 jsonb 文本。
     *
     * @param json jsonb 文本
     * @return 维度列表；文本为空时返回 null
     */
    private List<DimensionScore> parse(String json) throws SQLException {
        if (json == null || json.isBlank()) {
            return null;
        }
        try {
            return OBJECT_MAPPER.readValue(json, TYPE_REFERENCE);
        } catch (Exception ex) {
            throw new SQLException("维度 JSONB 反序列化失败: " + json, ex);
        }
    }
}
