// Illustrative test written for this demo (not taken from any dataset).
@Test
public void testJobFinishesAfterSubmit() throws Exception {
    JobClient client = new JobClient(server.getUrl());
    String id = client.submit(new SleepJob(200));
    Thread.sleep(500); // wait for the background worker to pick the job up
    assertEquals(JobStatus.SUCCEEDED, client.getStatus(id));
}
