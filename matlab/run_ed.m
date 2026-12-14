function traces = run_ed(outputDir, mode)
%RUN_ED Simulate four consensus economic dispatch experiments.
%   R = run_ed() uses analytical mode and returns four case tables. R{4}.p_29 is the
%   flexible load that disconnects at 6 s and reconnects at 12 s.
%   R = run_ed('results', 'reference') also exports case1.csv ... case4.csv.
%   R = run_ed('', 'physical') imposes nonnegative lower bounds.
%   R = run_ed('', 'analytical') omits the default bounds. Case 3 still
%   sets two lower limits. Signed outputs are mathematical diagnostics.
%   The reference bounds allow signed power, as in the supplied examples.
%   See Xie et al. (2016), DOI 10.16081/j.issn.1006-6047.2016.02.018.

if nargin < 1
    outputDir = '';
end
if nargin < 2
    mode = 'analytical';
end
if ~(ischar(mode) || (isstring(mode) && isscalar(mode))) || ...
        ~any(strcmp(mode, {'reference','physical','analytical'}))
    error('edconsensus:mode', 'Use reference, physical or analytical.');
end
if ~(ischar(outputDir) || (isstring(outputDir) && isscalar(outputDir)))
    error('edconsensus:directory', 'Provide one output directory.');
end
outputDir = char(outputDir);
if ~isempty(outputDir)
    for n = 1:4
        if isfile(fullfile(outputDir, sprintf('case%d.csv', n)))
            error('edconsensus:exists', 'Choose a new directory to protect existing results.');
        end
    end
end
if ~isempty(outputDir) && ~isfolder(outputDir)
    [ok, message] = mkdir(outputDir);
    if ~ok
        error('edconsensus:mkdir', '%s', message);
    end
end

folder = fullfile(fileparts(mfilename('fullpath')), '..', 'src', 'edconsensus', 'data');
units = readtable(fullfile(folder, 'agents.csv'));
edges = readtable(fullfile(folder, 'edges.csv'));
gen = strcmp(units.kind, 'G');
loadMask = strcmp(units.kind, 'D');
assert(isequal(units.id, (1:29)') && all(gen(1:10)) && all(loadMask(11:29)), ...
    'Expected IDs 1-10 for generators and 11-29 for loads.');
coefficients = [units.linear, units.quadratic, units.initial_mw];
assert(all(isfinite(coefficients(:))) && all(units.initial_mw >= 0) && ...
    all(units.quadratic(gen) > 0) && all(units.quadratic(loadMask) < 0), ...
    'Invalid cost, utility or initial power data.');
assert(all(ismember(edges.topology2, [0 1])) && all(edges.u < edges.v) && ...
    all(ismember([edges.u; edges.v], units.id)) && ...
    size(unique([edges.u, edges.v], 'rows'), 1) == height(edges), ...
    'Expected unique ordered undirected edges with a binary topology flag.');

% Changes to membership alter the neighbour count of each adjacent node.
allOnline = true(29,1);
without29 = allOnline;
without29(29) = false;
base = neighbourMean(edges, allOnline);
sparseCase = neighbourMean(edges(edges.topology2 == 1,:), allOnline);
reduced = neighbourMean(edges, without29);

horizon = [300 800 300 1000];
traces = cell(1, 4);
for scenario = 1:4
    weights = base;
    if scenario == 2
        weights = sparseCase;
    end
    traces{scenario} = simulate(units, gen, weights, reduced, scenario, ...
        horizon(scenario), mode);
    if ~isempty(outputDir)
        path = fullfile(outputDir, sprintf('case%d.csv', scenario));
        exportTrace(path, traces{scenario});
    end
end
end

function W = neighbourMean(edges, online)
n = numel(online);
links = sparse(edges.u, edges.v, ones(height(edges),1), n, n);
links = links + links.';
links(~online,:) = 0;
links(:,~online) = 0;
groups = conncomp(graph(links(online,online)));
assert(all(groups == 1), 'Communication graph is disconnected.');
degrees = full(sum(links,2));
W = spdiags(1 ./ max(1,degrees), 0, n, n) * links;
assert(all(abs(sum(W(online,:),2) - 1) < 1e-12), 'Invalid neighbour weights.');
end

function trace = simulate(units, gen, W, reduced, scenario, updates, mode)
n = height(units);
p0 = units.initial_mw;
slope = 2 * units.quadratic;
intercept = units.linear;
upper = 2.5 * p0;
lower = -upper;
if strcmp(mode, 'physical')
    lower(:) = 0;
elseif strcmp(mode, 'analytical')
    lower(:) = -Inf;
    upper(:) = Inf;
end
if scenario == 3
    lower([2 11]) = [100; 50];
end
leaderGain = zeros(n,1);
leaderGain([1 11]) = 0.005;

% Column k+1 represents sample k. Both updates use only the previous sample.
mw = zeros(n,updates+1);
price = zeros(n,updates+1);
mw(:,1) = p0;
price(:,1) = intercept + slope .* p0;
for k = 1:updates
    mixing = W;
    if scenario == 4 && k-1 >= 300 && k-1 < 600
        mixing = reduced;
    end
    mismatch = sum(mw(~gen,k)) - sum(mw(gen,k));
    price(:,k+1) = mixing * price(:,k) + leaderGain * mismatch;
    proposal = (price(:,k) - intercept) ./ slope;
    mw(:,k+1) = min(upper, max(lower, proposal));

    % Apply the event before measuring the new imbalance. The other 28
    % agents retain their updated states and never see a stale mismatch.
    if scenario == 4
        if k >= 300 && k < 600
            mw(29,k+1) = 0;
            price(29,k+1) = 0;
        elseif k == 600
            mw(29,k+1) = p0(29);
            price(29,k+1) = price(29,1);
        end
    end
end

samples = (0:updates)';
supply = sum(mw(gen,:),1)';
demand = sum(mw(~gen,:),1)';
values = [samples, samples*0.02, supply, demand, demand-supply, price.', mw.'];
names = [{'k','time_s','generation_mw','demand_mw','mismatch_mw'}, ...
         arrayfun(@(j) sprintf('lambda_%d', j), 1:n, 'UniformOutput', false), ...
         arrayfun(@(j) sprintf('p_%d', j), 1:n, 'UniformOutput', false)];
trace = array2table(values, 'VariableNames', names);
end

function exportTrace(path, trace)
% Preserve double precision for cross-implementation comparisons.
[fid, message] = fopen(path, 'wt');
if fid < 0
    error('edconsensus:write', '%s', message);
end
guard = onCleanup(@() fclose(fid)); %#ok<NASGU>
fprintf(fid, '%s\n', strjoin(trace.Properties.VariableNames, ','));
row = [repmat('%.17g,', 1, width(trace)-1), '%.17g\n'];
fprintf(fid, row, trace{:,:}.');
[message, code] = ferror(fid);
if code ~= 0
    error('edconsensus:write', '%s', message);
end
end
