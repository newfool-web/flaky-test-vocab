// Illustrative test written for this demo (not taken from any dataset).
@Test
public void testSerializeFieldsToJson() {
    Map<String, Object> fields = new HashMap<>();
    fields.put("name", "alice");
    fields.put("age", 31);
    String json = JsonWriter.toJson(fields);
    assertEquals("{\"name\":\"alice\",\"age\":31}", json); // HashMap iteration order is not guaranteed
}
