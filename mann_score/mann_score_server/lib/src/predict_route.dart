import 'package:http/http.dart' as http;
import 'package:serverpod/serverpod.dart';

class ProxyRoute extends Route {
  ProxyRoute(this.apipath) : super(methods: {Method.post});

  final String apipath;

  @override
  Future<Result> handleCall(Session session, Request request) async {
    final res = await http.post(
      Uri.parse('https://mann-score-xxcp.vercel.app$apipath'),
      headers: {'Content-Type': 'application/json'},
      body: await request.readAsString(),
    );
    return Response(
      res.statusCode,
      body: Body.fromString(res.body, mimeType: MimeType.json),
    );
  }
}